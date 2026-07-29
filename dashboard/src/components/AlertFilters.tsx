import React from 'react';
import { AlertFilter, SOUND_CLASSES } from '../api';
import { Filter, Clock, X } from 'lucide-react';

interface AlertFiltersProps {
  filter: AlertFilter;
  onChange: (filter: AlertFilter) => void;
}

export const AlertFilters: React.FC<AlertFiltersProps> = ({ filter, onChange }) => {
  const hasFilter = filter.soundClass || filter.timeStart || filter.timeEnd;

  const clearFilters = () => {
    onChange({ soundClass: null, timeStart: null, timeEnd: null });
  };

  return (
    <div className="bg-slate-800/50 border border-slate-700 rounded-lg p-4 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-slate-200 text-sm font-semibold">
          <Filter className="h-4 w-4 text-sky-400" />
          Filter Events
        </div>
        {hasFilter && (
          <button
            onClick={clearFilters}
            className="flex items-center gap-1 text-xs font-semibold text-slate-400 hover:text-slate-200 transition-colors"
          >
            <X className="h-3 w-3" />
            Clear
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="space-y-1.5">
          <label htmlFor="sound-class-filter" className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
            Sound Class
          </label>
          <select
            id="sound-class-filter"
            value={filter.soundClass ?? ''}
            onChange={(e) => onChange({ ...filter, soundClass: e.target.value || null })}
            className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          >
            <option value="">All classes</option>
            {SOUND_CLASSES.map(cls => (
              <option key={cls} value={cls}>
                {cls.replace(/_/g, ' ')}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="time-start-filter" className="flex items-center gap-1 text-xs font-semibold text-slate-400 uppercase tracking-wider">
            <Clock className="h-3 w-3" />
            From
          </label>
          <input
            id="time-start-filter"
            type="time"
            value={filter.timeStart ?? ''}
            onChange={(e) => onChange({ ...filter, timeStart: e.target.value || null })}
            className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor="time-end-filter" className="flex items-center gap-1 text-xs font-semibold text-slate-400 uppercase tracking-wider">
            <Clock className="h-3 w-3" />
            Until
          </label>
          <input
            id="time-end-filter"
            type="time"
            value={filter.timeEnd ?? ''}
            onChange={(e) => onChange({ ...filter, timeEnd: e.target.value || null })}
            className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-sky-500"
          />
        </div>
      </div>
    </div>
  );
};
