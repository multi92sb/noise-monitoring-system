import React, { useState } from 'react';
import { api, PairedSpeaker, SpeakerCredentials } from '../api';
import { Volume2, Trash2, Link2, RefreshCw } from 'lucide-react';

interface SpeakerManagerProps {
  deviceId: string;
}

const emptySpeaker: PairedSpeaker & SpeakerCredentials = {
  speaker_id: '',
  name: '',
  vendor: 'Hikvision',
  model: '',
  host: '',
  status: 'pending',
  username: '',
  password: ''
};

export const SpeakerManager: React.FC<SpeakerManagerProps> = ({ deviceId }) => {
  const [speakers, setSpeakers] = useState<PairedSpeaker[]>([]);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState(emptySpeaker);
  const [message, setMessage] = useState<string | null>(null);

  const refresh = async () => {
    setLoading(true);
    try {
      const list = await api.getSpeakers(deviceId);
      setSpeakers(list);
    } finally {
      setLoading(false);
    }
  };

  const handlePair = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    if (!form.speaker_id || !form.host) return;

    await api.pairSpeaker(deviceId, form);
    setForm(emptySpeaker);
    await refresh();
    setMessage('Speaker paired. Credentials are queued for the Device.');
  };

  const handleUnpair = async (speakerId: string) => {
    await api.unpairSpeaker(deviceId, speakerId);
    await refresh();
  };

  React.useEffect(() => {
    refresh();
  }, [deviceId]);

  const statusBadge = (status: PairedSpeaker['status']) => {
    const styles: Record<PairedSpeaker['status'], string> = {
      pending: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20',
      paired: 'bg-green-500/10 text-green-400 border-green-500/20',
      failed: 'bg-red-500/10 text-red-400 border-red-500/20',
      degraded: 'bg-orange-500/10 text-orange-400 border-orange-500/20'
    };
    return (
      <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded border ${styles[status]}`}>
        {status}
      </span>
    );
  };

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Volume2 className="h-5 w-5 text-sky-400" />
          <h2 className="text-lg font-semibold text-slate-100">Paired Speakers</h2>
        </div>
        <button
          onClick={refresh}
          disabled={loading}
          className="p-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-200 transition-colors disabled:opacity-50"
          aria-label="Refresh speakers"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      <p className="text-xs text-slate-400">
        The preferred V1 deterrent. A paired IP speaker plays targeted, volume-controlled spoken warnings during Noise Events.
      </p>

      {message && (
        <div className="text-xs font-semibold text-sky-400 bg-sky-500/10 border border-sky-500/20 px-3 py-2 rounded-lg">
          {message}
        </div>
      )}

      {speakers.length === 0 ? (
        <p className="text-sm text-slate-400">No speakers paired. Add a Hikvision IP speaker to enable on-the-spot warnings.</p>
      ) : (
        <ul className="space-y-2">
          {speakers.map((speaker) => (
            <li
              key={speaker.speaker_id}
              className="flex items-center justify-between bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-3"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-200 text-sm">{speaker.name || speaker.speaker_id}</span>
                  {statusBadge(speaker.status)}
                </div>
                <p className="text-xs text-slate-500 font-mono mt-0.5">{speaker.host}</p>
              </div>
              <button
                onClick={() => handleUnpair(speaker.speaker_id)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                aria-label={`Unpair ${speaker.name || speaker.speaker_id}`}
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={handlePair} className="border-t border-slate-700 pt-5 space-y-4">
        <div className="flex items-center gap-2">
          <Link2 className="h-4 w-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-slate-200">Pair a Speaker</h3>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <input
            type="text"
            placeholder="Speaker ID"
            value={form.speaker_id}
            onChange={(e) => setForm({ ...form, speaker_id: e.target.value })}
            required
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
          <input
            type="text"
            placeholder="Friendly name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
          <input
            type="text"
            placeholder="Vendor (e.g. Hikvision)"
            value={form.vendor}
            onChange={(e) => setForm({ ...form, vendor: e.target.value })}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
          <input
            type="text"
            placeholder="Model"
            value={form.model}
            onChange={(e) => setForm({ ...form, model: e.target.value })}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
          <input
            type="text"
            placeholder="Speaker host (IP or hostname)"
            value={form.host}
            onChange={(e) => setForm({ ...form, host: e.target.value })}
            required
            className="md:col-span-2 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
          <input
            type="text"
            placeholder="Username"
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
          <input
            type="password"
            placeholder="Password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
        </div>

        <button
          type="submit"
          className="w-full md:w-auto px-4 py-2 bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold rounded-lg transition-colors"
        >
          Pair Speaker
        </button>
      </form>
    </div>
  );
};
