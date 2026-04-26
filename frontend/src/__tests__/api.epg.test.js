import { beforeEach, describe, expect, it, vi } from 'vitest';

const { getToken, updateEPGStore, emptyStore } = vi.hoisted(() => ({
  getToken: vi.fn(async () => 'token'),
  updateEPGStore: vi.fn(),
  emptyStore: { getState: () => ({}) },
}));

vi.mock('../store/auth', () => ({
  default: {
    getState: () => ({ getToken }),
  },
}));
vi.mock('../store/channels', () => ({ default: emptyStore }));
vi.mock('../store/logos', () => ({ default: emptyStore }));
vi.mock('../store/userAgents', () => ({ default: emptyStore }));
vi.mock('../store/playlists', () => ({ default: emptyStore }));
vi.mock('../store/streams', () => ({ default: emptyStore }));
vi.mock('../store/streamProfiles', () => ({ default: emptyStore }));
vi.mock('../store/settings', () => ({ default: emptyStore }));
vi.mock('../store/channelsTable', () => ({ default: emptyStore }));
vi.mock('../store/streamsTable', () => ({ default: emptyStore }));
vi.mock('../store/users', () => ({ default: emptyStore }));
vi.mock('../store/connect', () => ({ default: emptyStore }));
vi.mock('../store/epgs', () => ({
  default: {
    getState: () => ({ updateEPG: updateEPGStore }),
  },
}));
vi.mock('@mantine/notifications', () => ({
  notifications: {
    show: vi.fn(),
  },
}));

import API from '../api.js';

describe('API.updateEPG', () => {
  beforeEach(() => {
    updateEPGStore.mockReset();
    getToken.mockClear();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        id: 42,
        source_type: 'schedules_direct',
        url: '',
      }),
    });
  });

  it('keeps an explicit empty url when clearing xmltv state on update', async () => {
    await API.updateEPG({
      id: 42,
      source_type: 'schedules_direct',
      url: '',
      custom_properties: {},
    });

    const [, options] = global.fetch.mock.calls[0];
    const body = JSON.parse(options.body);

    expect(body.url).toBe('');
    expect(body.source_type).toBe('schedules_direct');
    expect(updateEPGStore).toHaveBeenCalledWith(
      expect.objectContaining({ id: 42, url: '' })
    );
  });
});
