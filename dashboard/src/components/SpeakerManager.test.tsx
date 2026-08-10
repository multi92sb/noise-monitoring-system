import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SpeakerManager } from './SpeakerManager';
import { api } from '../api';

describe('SpeakerManager', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('renders empty message when no speakers are paired', async () => {
    render(<SpeakerManager deviceId="sn-123" />);

    expect(await screen.findByText(/No speakers paired/i)).toBeInTheDocument();
  });

  it('lists paired speakers after refresh', async () => {
    await api.pairSpeaker('sn-123', {
      speaker_id: 'spk-1',
      name: 'Delivery Area Speaker',
      vendor: 'Hikvision',
      model: 'DS-PA2A',
      host: '192.168.1.50',
      username: 'admin',
      password: 'secret'
    });

    render(<SpeakerManager deviceId="sn-123" />);

    expect(await screen.findByText('Delivery Area Speaker')).toBeInTheDocument();
    expect(screen.getByText('pending')).toBeInTheDocument();
  });

  it('pairs a speaker from the form', async () => {
    const user = userEvent.setup();
    render(<SpeakerManager deviceId="sn-123" />);

    await user.type(screen.getByPlaceholderText('Speaker ID'), 'spk-2');
    await user.type(screen.getByPlaceholderText('Friendly name'), 'Entrance Speaker');
    await user.type(screen.getByPlaceholderText('Vendor (e.g. Hikvision)'), 'Hikvision');
    await user.type(screen.getByPlaceholderText('Speaker host (IP or hostname)'), '192.168.1.51');
    await user.type(screen.getByPlaceholderText('Username'), 'admin');
    await user.type(screen.getByPlaceholderText('Password'), 'secret');

    await user.click(screen.getByRole('button', { name: /Pair Speaker/i }));

    await waitFor(() => {
      expect(screen.getByText('Entrance Speaker')).toBeInTheDocument();
    });
  });

  it('unpairs a speaker', async () => {
    const user = userEvent.setup();
    await api.pairSpeaker('sn-123', {
      speaker_id: 'spk-1',
      name: 'Delivery Area Speaker',
      vendor: 'Hikvision',
      model: '',
      host: '192.168.1.50',
      username: 'admin',
      password: 'secret'
    });

    render(<SpeakerManager deviceId="sn-123" />);
    expect(await screen.findByText('Delivery Area Speaker')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Unpair Delivery Area Speaker/i }));

    await waitFor(() => {
      expect(screen.queryByText('Delivery Area Speaker')).not.toBeInTheDocument();
    });
  });
});
