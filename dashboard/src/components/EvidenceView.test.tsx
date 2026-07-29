import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { EvidenceView } from './EvidenceView';
import { AlertEvent } from '../api';

const eventWithBookmarks: AlertEvent = {
  id: 'evt-101',
  timestamp: 1782849520,
  peak_db: 88.5,
  duration_minutes: 8,
  threshold_config: 76,
  sound_class: 'crate_banging',
  bookmarks: [
    {
      camera_id: 'cam-1',
      camera_name: 'Delivery Area',
      x_addr: 'http://192.168.1.42/onvif/device_service',
      event_start: 1782849520,
      event_end: 1782849520 + 8 * 60,
      where_to_view: 'View footage on Delivery Area between start and end.'
    }
  ]
};

const eventWithoutBookmarks: AlertEvent = {
  id: 'evt-102',
  timestamp: 1782849520,
  peak_db: 82.0,
  duration_minutes: 10,
  threshold_config: 80,
  sound_class: 'unknown'
};

describe('EvidenceView', () => {
  beforeEach(() => {
    document.body.innerHTML = '';
  });

  it('renders measurements, Sound Class, and bookmarks', () => {
    render(<EvidenceView event={eventWithBookmarks} onClose={() => {}} />);

    expect(screen.getByText('Complaint Evidence')).toBeInTheDocument();
    expect(screen.getByText('88.5 dB')).toBeInTheDocument();
    expect(screen.getByText('crate banging')).toBeInTheDocument();
    expect(screen.getByText('Delivery Area')).toBeInTheDocument();
    expect(screen.getByText(/View footage on Delivery Area/i)).toBeInTheDocument();
  });

  it('shows Audio-Only message when no bookmarks exist', () => {
    render(<EvidenceView event={eventWithoutBookmarks} onClose={() => {}} />);

    expect(screen.getByText(/No Paired Cameras/i)).toBeInTheDocument();
    expect(screen.getByText(/Audio-Only Mode/i)).toBeInTheDocument();
  });

  it('displays privacy notice about no cloud video', () => {
    render(<EvidenceView event={eventWithBookmarks} onClose={() => {}} />);

    expect(screen.getByText(/No video or audio is stored in the dashboard/i)).toBeInTheDocument();
  });
});
