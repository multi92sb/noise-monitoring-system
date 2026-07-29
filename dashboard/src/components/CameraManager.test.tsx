import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { CameraManager } from './CameraManager';
import { api } from '../api';

describe('CameraManager', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('renders Audio-Only message when no cameras are paired', async () => {
    render(<CameraManager deviceId="sn-123" />);

    expect(await screen.findByText(/No cameras paired/i)).toBeInTheDocument();
    expect(screen.getByText(/Audio-Only Mode/i)).toBeInTheDocument();
  });

  it('lists paired cameras after refresh', async () => {
    await api.pairCamera('sn-123', {
      camera_id: 'cam-1',
      name: 'Delivery Area',
      vendor: 'Hikvision',
      model: 'DS-2CD2347G2-LU',
      x_addr: 'http://192.168.1.42/onvif/device_service',
      username: 'admin',
      password: 'secret'
    });

    render(<CameraManager deviceId="sn-123" />);

    expect(await screen.findByText('Delivery Area')).toBeInTheDocument();
    expect(screen.getByText('pending')).toBeInTheDocument();
  });

  it('pairs a camera from the form', async () => {
    const user = userEvent.setup();
    render(<CameraManager deviceId="sn-123" />);

    await user.type(screen.getByPlaceholderText('Camera ID'), 'cam-2');
    await user.type(screen.getByPlaceholderText('Friendly name'), 'Entrance');
    await user.type(screen.getByPlaceholderText('Vendor (e.g. Hikvision)'), 'Hikvision');
    await user.type(screen.getByPlaceholderText('ONVIF xAddr URL'), 'http://192.168.1.43/onvif/device_service');
    await user.type(screen.getByPlaceholderText('Username'), 'admin');
    await user.type(screen.getByPlaceholderText('Password'), 'secret');

    await user.click(screen.getByRole('button', { name: /Pair Camera/i }));

    await waitFor(() => {
      expect(screen.getByText('Entrance')).toBeInTheDocument();
    });
  });

  it('unpairs a camera', async () => {
    const user = userEvent.setup();
    await api.pairCamera('sn-123', {
      camera_id: 'cam-1',
      name: 'Delivery Area',
      vendor: 'Hikvision',
      model: '',
      x_addr: 'http://192.168.1.42/onvif/device_service',
      username: 'admin',
      password: 'secret'
    });

    render(<CameraManager deviceId="sn-123" />);
    expect(await screen.findByText('Delivery Area')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Unpair Delivery Area/i }));

    await waitFor(() => {
      expect(screen.queryByText('Delivery Area')).not.toBeInTheDocument();
    });
  });
});
