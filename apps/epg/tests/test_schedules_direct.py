import os
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.epg.models import EPGSource
from apps.epg.serializers import EPGSourceSerializer
from apps.epg.tasks import fetch_schedules_direct, refresh_epg_data


class SchedulesDirectSerializerTests(TestCase):
    def test_normalizes_schedules_direct_custom_properties(self):
        serializer = EPGSourceSerializer(
            data={
                "name": "Schedules Direct",
                "source_type": "schedules_direct",
                "is_active": True,
                "refresh_interval": 24,
                "custom_properties": {
                    "username": " sd-user ",
                    "password": " sd-pass ",
                    "lineups": "USA-TEST-1-X, USA-TEST-2-X, USA-TEST-1-X",
                    "fetch_days": "4",
                },
            }
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data["custom_properties"],
            {
                "username": "sd-user",
                "password": "sd-pass",
                "lineups": ["USA-TEST-1-X", "USA-TEST-2-X"],
                "fetch_days": 4,
                "channel_id_format": "default",
                "previously_shown_format": "date",
            },
        )

    def test_requires_username_password_and_lineups(self):
        serializer = EPGSourceSerializer(
            data={
                "name": "Broken SD",
                "source_type": "schedules_direct",
                "is_active": True,
                "refresh_interval": 24,
                "custom_properties": {},
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertEqual(
            serializer.errors["custom_properties"]["username"][0],
            "Schedules Direct username is required.",
        )
        self.assertEqual(
            serializer.errors["custom_properties"]["password"][0],
            "Schedules Direct password is required.",
        )
        self.assertEqual(
            serializer.errors["custom_properties"]["lineups"][0],
            "At least one Schedules Direct lineup is required.",
        )

    def test_redacts_password_in_representation(self):
        source = EPGSource.objects.create(
            name="Schedules Direct",
            source_type="schedules_direct",
            custom_properties={
                "username": "sd-user",
                "password": "sd-pass",
                "lineups": ["USA-TEST-1-X"],
                "fetch_days": 2,
            },
        )

        data = EPGSourceSerializer(source).data

        self.assertEqual(data["custom_properties"]["username"], "sd-user")
        self.assertEqual(data["custom_properties"]["password"], "")

    def test_preserves_existing_password_when_edit_leaves_it_blank(self):
        source = EPGSource.objects.create(
            name="Schedules Direct",
            source_type="schedules_direct",
            custom_properties={
                "username": "sd-user",
                "password": "sd-pass",
                "lineups": ["USA-TEST-1-X"],
                "fetch_days": 2,
            },
        )

        serializer = EPGSourceSerializer(
            source,
            data={
                "custom_properties": {
                    "username": "sd-user",
                    "password": "",
                    "lineups": ["USA-TEST-2-X"],
                    "fetch_days": 4,
                }
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated = serializer.save()

        self.assertEqual(updated.custom_properties["password"], "sd-pass")
        self.assertEqual(updated.custom_properties["lineups"], ["USA-TEST-2-X"])

    def test_switching_to_xmltv_clears_schedules_direct_custom_properties(self):
        source = EPGSource.objects.create(
            name="Schedules Direct",
            source_type="schedules_direct",
            custom_properties={
                "username": "sd-user",
                "password": "sd-pass",
                "lineups": ["USA-TEST-1-X"],
                "fetch_days": 2,
            },
        )

        serializer = EPGSourceSerializer(
            source,
            data={
                "source_type": "xmltv",
                "url": "http://example.com/epg.xml",
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated = serializer.save()

        self.assertEqual(updated.source_type, "xmltv")
        self.assertEqual(updated.custom_properties, {})


class SchedulesDirectFetchTests(TestCase):
    def _create_source(self, **overrides):
        custom_properties = {
            "username": "sd-user",
            "password": "sd-pass",
            "lineups": ["USA-TEST-1-X", "USA-TEST-2-X"],
            "fetch_days": 3,
        }
        custom_properties.update(overrides.pop("custom_properties", {}))
        return EPGSource.objects.create(
            name="Schedules Direct",
            source_type="schedules_direct",
            custom_properties=custom_properties,
            **overrides,
        )

    def test_fetch_schedules_direct_writes_xmltv_output(self):
        source = self._create_source()

        with TemporaryDirectory() as tmpdir, override_settings(MEDIA_ROOT=tmpdir):
            captured = {}

            def fake_run(command, capture_output, text, timeout):
                config_path = command[command.index("--config-file") + 1]
                output_path = command[command.index("--output") + 1]
                with open(config_path, "r", encoding="utf-8") as config_file:
                    captured["config"] = config_file.read()
                captured["config_path"] = config_path
                with open(output_path, "w", encoding="utf-8") as output_file:
                    output_file.write('<?xml version="1.0" encoding="UTF-8"?><tv></tv>')
                return subprocess.CompletedProcess(command, 0, "", "")

            with patch("apps.epg.tasks.shutil.which", return_value="/usr/bin/tv_grab_zz_sdjson"), patch(
                "apps.epg.tasks.subprocess.run",
                side_effect=fake_run,
            ), patch("apps.epg.tasks.send_epg_update"):
                result = fetch_schedules_direct(source)

            self.assertTrue(result)
            source.refresh_from_db()
            self.assertEqual(source.status, EPGSource.STATUS_PARSING)
            self.assertTrue(source.file_path.endswith(".xml"))
            self.assertTrue(os.path.exists(source.file_path))
            self.assertIn("username=sd-user", captured["config"])
            self.assertIn("password=sd-pass", captured["config"])
            self.assertIn("lineup=USA-TEST-1-X", captured["config"])
            self.assertIn("lineup=USA-TEST-2-X", captured["config"])
            self.assertFalse(os.path.exists(captured["config_path"]))

    def test_fetch_schedules_direct_rejects_missing_configuration(self):
        source = self._create_source(
            custom_properties={
                "username": "",
                "password": "",
                "lineups": [],
            }
        )

        with patch("apps.epg.tasks.send_epg_update"):
            result = fetch_schedules_direct(source)

        self.assertFalse(result)
        source.refresh_from_db()
        self.assertEqual(source.status, EPGSource.STATUS_ERROR)
        self.assertIn("username", source.last_message.lower())

    def test_fetch_schedules_direct_reports_missing_grabber(self):
        source = self._create_source()

        with patch("apps.epg.tasks.shutil.which", return_value=None), patch(
            "apps.epg.tasks.send_epg_update"
        ):
            result = fetch_schedules_direct(source)

        self.assertFalse(result)
        source.refresh_from_db()
        self.assertEqual(source.status, EPGSource.STATUS_ERROR)
        self.assertIn("grabber not installed", source.last_message.lower())

    @patch("apps.epg.tasks.acquire_task_lock", return_value=True)
    @patch("apps.epg.tasks.release_task_lock")
    @patch("apps.epg.tasks.TaskLockRenewer")
    @patch("apps.epg.tasks.fetch_schedules_direct", return_value=True)
    @patch("apps.epg.tasks.parse_channels_only", return_value=True)
    @patch("apps.epg.tasks.parse_programs_for_source")
    @patch("apps.channels.tasks.evaluate_series_rules.delay")
    def test_refresh_epg_data_uses_xmltv_parse_flow_for_schedules_direct(
        self,
        _mock_series_rules,
        mock_parse_programs,
        mock_parse_channels,
        mock_fetch,
        mock_lock_renewer_cls,
        _mock_release,
        _mock_acquire,
    ):
        mock_lock_renewer = mock_lock_renewer_cls.return_value
        source = self._create_source(is_active=True)

        refresh_epg_data.run(source.id)

        fetched_source = mock_fetch.call_args.args[0]
        parsed_source = mock_parse_channels.call_args.args[0]
        programmed_source = mock_parse_programs.call_args.args[0]

        self.assertEqual(fetched_source.id, source.id)
        self.assertEqual(parsed_source.id, source.id)
        self.assertEqual(programmed_source.id, source.id)
        mock_lock_renewer.start.assert_called_once()
        self.assertTrue(mock_lock_renewer.stop.called)
