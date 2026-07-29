import { describe, it, expect, beforeEach } from 'vitest';
import { api } from './api';

const STORAGE_CAMERAS = 'noise_sentinel_cameras';

describe('camera sandbox API', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('getCameras returns an empty list by default', async () => {
    const cameras = await api.getCameras('sn-123');
    expect(cameras).toEqual([]);
  });

  it('pairCamera stores metadata without credentials', async () => {
    const result = await api.pairCamera('sn-123', {
      camera_id: 'cam-1',
      name: 'Delivery Area',
      vendor: 'Hikvision',
      model: 'DS-2CD2347G2-LU',
      x_addr: 'http://192.168.1.42/onvif/device_service',
      username: 'admin',
      password: 'secret123'
    });

    expect(result.camera_id).toBe('cam-1');
    expect(result.status).toBe('pending');

    const stored = JSON.parse(localStorage.getItem(STORAGE_CAMERAS) || '{}');
    const deviceCameras = stored['sn-123'] || [];
    expect(deviceCameras).toHaveLength(1);
    expect(deviceCameras[0].camera_id).toBe('cam-1');
    expect(deviceCameras[0].username).toBeUndefined();
    expect(deviceCameras[0].password).toBeUndefined();
  });

  it('getCameras returns paired cameras for a device', async () => {
    await api.pairCamera('sn-123', {
      camera_id: 'cam-1',
      name: 'Delivery Area',
      vendor: 'Hikvision',
      model: 'DS-2CD2347G2-LU',
      x_addr: 'http://192.168.1.42/onvif/device_service',
      username: 'admin',
      password: 'secret123'
    });

    const cameras = await api.getCameras('sn-123');
    expect(cameras).toHaveLength(1);
    expect(cameras[0].name).toBe('Delivery Area');
    expect(cameras[0].status).toBe('pending');
  });

  it('unpairCamera removes the camera from localStorage', async () => {
    await api.pairCamera('sn-123', {
      camera_id: 'cam-1',
      name: 'Delivery Area',
      vendor: 'Hikvision',
      model: 'DS-2CD2347G2-LU',
      x_addr: 'http://192.168.1.42/onvif/device_service',
      username: 'admin',
      password: 'secret123'
    });

    await api.unpairCamera('sn-123', 'cam-1');
    const cameras = await api.getCameras('sn-123');
    expect(cameras).toHaveLength(0);
  });
});
