import React from 'react';
import { AlertEvent } from '../api';
import { X, Video, Clock, Gauge, AlertTriangle, Music2 } from 'lucide-react';

interface EvidenceViewProps {
  event: AlertEvent;
  onClose: () => void;
}

export const EvidenceView: React.FC<EvidenceViewProps> = ({ event, onClose }) => {
  const startDate = new Date(event.timestamp * 1000).toLocaleString();
  const endDate = new Date((event.timestamp + event.duration_minutes * 60) * 1000).toLocaleString();

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4" role="dialog" aria-modal="true">
      <div className="w-full max-w-2xl max-h-[90vh] overflow-y-auto bg-slate-900 border border-slate-700 rounded-xl shadow-2xl">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-rose-400" />
            <h2 className="text-lg font-bold text-white">Complaint Evidence</h2>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            aria-label="Close evidence view"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* Measurements */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-4">
              <div className="flex items-center gap-2 text-slate-400 text-xs font-semibold uppercase tracking-wider mb-1">
                <Clock className="h-3.5 w-3.5" />
                Started
              </div>
              <p className="text-sm font-semibold text-slate-200">{startDate}</p>
            </div>

            <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-4">
              <div className="flex items-center gap-2 text-slate-400 text-xs font-semibold uppercase tracking-wider mb-1">
                <Gauge className="h-3.5 w-3.5" />
                Peak dBA
              </div>
              <p className="text-xl font-bold text-rose-400">{event.peak_db} dB</p>
            </div>

            <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-4">
              <div className="flex items-center gap-2 text-slate-400 text-xs font-semibold uppercase tracking-wider mb-1">
                <Music2 className="h-3.5 w-3.5" />
                Sound Class
              </div>
              <p className="text-sm font-semibold text-sky-300 capitalize">{event.sound_class.replace(/_/g, ' ')}</p>
            </div>
          </div>

          <div className="bg-slate-800/30 border border-slate-700 rounded-lg p-4 space-y-2">
            <p className="text-sm text-slate-300">
              <span className="text-slate-500 font-semibold">Duration:</span>{' '}
              {event.duration_minutes} minutes
            </p>
            <p className="text-sm text-slate-300">
              <span className="text-slate-500 font-semibold">Configured limit:</span>{' '}
              {event.threshold_config} dB
            </p>
            <p className="text-sm text-slate-300">
              <span className="text-slate-500 font-semibold">Ended:</span>{' '}
              {endDate}
            </p>
          </div>

          {/* Bookmarks */}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Video className="h-4 w-4 text-sky-400" />
              <h3 className="text-sm font-semibold text-slate-200 uppercase tracking-wider">Event Bookmarks</h3>
            </div>

            {!event.bookmarks || event.bookmarks.length === 0 ? (
              <p className="text-sm text-slate-400 bg-slate-800/30 border border-slate-700 rounded-lg px-4 py-3">
                No Paired Cameras. This Device was running in Audio-Only Mode.
              </p>
            ) : (
              <ul className="space-y-3">
                {event.bookmarks.map(bookmark => (
                  <li
                    key={bookmark.camera_id}
                    className="bg-slate-800/50 border border-slate-700 rounded-lg p-4 space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-200 text-sm">{bookmark.camera_name}</span>
                      <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded border bg-slate-700 text-slate-300 border-slate-600">
                        {bookmark.camera_id}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 font-mono break-all">{bookmark.x_addr}</p>
                    <p className="text-sm text-slate-300 leading-relaxed">{bookmark.where_to_view}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="text-xs text-slate-500 bg-slate-800/30 border border-slate-700 rounded-lg px-4 py-3">
            No video or audio is stored in the dashboard. Footage remains in your camera&apos;s recorder — these bookmarks tell you exactly when and where to look.
          </div>
        </div>
      </div>
    </div>
  );
};
