import React from 'react';

function JobCard({ job }) {
  const sourceLabel = job.source_label || (job.source === 'live' ? 'Adzuna (Live)' : 'Historical Dataset');
  const sourceClass =
    job.source === 'live'
      ? 'bg-emerald-100 text-emerald-800'
      : 'bg-amber-100 text-amber-800';

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-slate-900">{job.title || 'Untitled role'}</p>
          <p className="text-slate-600">{job.company || 'Company not listed'}</p>
          <p className="text-slate-500">{job.location || 'Location not listed'}</p>
        </div>
        <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${sourceClass}`}>
          {sourceLabel}
        </span>
      </div>
      {job.salary != null && job.salary !== '' && (
        <p className="mt-2 text-slate-600">Salary: {job.salary}</p>
      )}
      {job.url && (
        <a
          href={job.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-block text-indigo-600 hover:text-indigo-700"
        >
          View listing
        </a>
      )}
    </div>
  );
}

export default function JobResults({ jobs = [] }) {
  if (!jobs.length) return null;

  const liveJobs = jobs.filter((job) => job.source === 'live');
  const datasetJobs = jobs.filter((job) => job.source === 'dataset');

  return (
    <div className="mt-3 space-y-4">
      {liveJobs.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold text-slate-800">Current Live Openings</h4>
          <div className="space-y-2">
            {liveJobs.map((job, index) => (
              <JobCard key={`live-${index}`} job={job} />
            ))}
          </div>
        </div>
      )}

      {datasetJobs.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold text-slate-800">Historical Dataset Jobs</h4>
          <div className="space-y-2">
            {datasetJobs.map((job, index) => (
              <JobCard key={`dataset-${index}`} job={job} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
