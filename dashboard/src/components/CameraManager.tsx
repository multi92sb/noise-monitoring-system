import React, { useState } from 'react';
import { api, PairedCamera, CameraCredentials } from '../api';
import { Camera, Trash2, Link2, Loader2, RefreshCw } from 'lucide-react';

interface CameraManagerProps {
  deviceId: string;
}

const emptyCamera: PairedCamera & CameraCredentials = {
  camera_id: '',
  name: '',
  vendor: 'Hikvision',
  model: '',
  x_addr: '',
  status: 'discovered',
  username: '',
  password: ''
};

export const CameraManager: React.FC<CameraManagerProps> = ({ deviceId }) => {
  const [cameras, setCameras] = useState<PairedCamera[]>([]);
  const [loading, setLoading] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [form, setForm] = useState(emptyCamera);
  const [message, setMessage] = useState<string | null>(null);

  const refresh = async () => {
    setLoading(true);
    try {
      const list = await api.getCameras(deviceId);
      setCameras(list);
    } finally {
      setLoading(false);
    }
  };

  const handleDiscover = async () => {
    setDiscovering(true);
    setMessage(null);
    try {
      await api.requestDiscovery(deviceId);
      // In sandbox mode we simulate a discovered camera so the UI is testable.
      const discovered: PairedCamera = {
        camera_id: 'discovered-1',
        name: 'Discovered ONVIF Camera',
        vendor: 'unknown',
        model: '',
        x_addr: 'http://192.168.1.42/onvif/device_service',
        status: 'discovered'
      };
      setForm({ ...emptyCamera, ...discovered });
      setMessage('Discovery requested. A simulated camera has been pre-filled below.');
    } finally {
      setDiscovering(false);
    }
  };

  const handlePair = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    if (!form.camera_id || !form.x_addr) return;

    await api.pairCamera(deviceId, form);
    setForm(emptyCamera);
    await refresh();
    setMessage('Camera paired. Credentials are queued for the Device.');
  };

  const handleUnpair = async (cameraId: string) => {
    await api.unpairCamera(deviceId, cameraId);
    await refresh();
  };

  React.useEffect(() => {
    refresh();
  }, [deviceId]);

  const statusBadge = (status: PairedCamera['status']) => {
    const styles: Record<PairedCamera['status'], string> = {
      discovered: 'bg-slate-700 text-slate-300 border-slate-600',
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
          <Camera className="h-5 w-5 text-sky-400" />
          <h2 className="text-lg font-semibold text-slate-100">Paired Cameras</h2>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleDiscover}
            disabled={discovering}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-200 text-xs font-semibold transition-colors disabled:opacity-50"
          >
            {discovering ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
            Discover
          </button>
          <button
            onClick={refresh}
            disabled={loading}
            className="p-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-200 transition-colors disabled:opacity-50"
            aria-label="Refresh cameras"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {message && (
        <div className="text-xs font-semibold text-sky-400 bg-sky-500/10 border border-sky-500/20 px-3 py-2 rounded-lg">
          {message}
        </div>
      )}

      {cameras.length === 0 ? (
        <p className="text-sm text-slate-400">No cameras paired. The Device is running in Audio-Only Mode.</p>
      ) : (
        <ul className="space-y-2">
          {cameras.map((camera) => (
            <li
              key={camera.camera_id}
              className="flex items-center justify-between bg-slate-900/50 border border-slate-700 rounded-lg px-4 py-3"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-200 text-sm">{camera.name || camera.camera_id}</span>
                  {statusBadge(camera.status)}
                </div>
                <p className="text-xs text-slate-500 font-mono mt-0.5">{camera.x_addr}</p>
              </div>
              <button
                onClick={() => handleUnpair(camera.camera_id)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                aria-label={`Unpair ${camera.name || camera.camera_id}`}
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
          <h3 className="text-sm font-semibold text-slate-200">Pair a Camera</h3>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <input
            type="text"
            placeholder="Camera ID"
            value={form.camera_id}
            onChange={(e) => setForm({ ...form, camera_id: e.target.value })}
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
            type="url"
            placeholder="ONVIF xAddr URL"
            value={form.x_addr}
            onChange={(e) => setForm({ ...form, x_addr: e.target.value })}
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
          Pair Camera
        </button>
      </form>
    </div>
  );
};
