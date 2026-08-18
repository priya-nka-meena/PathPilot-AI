import React from 'react';
import DashboardLayout from './DashboardLayout';

export default function DashboardPage() {
  return (
    <DashboardLayout>
      <div className="text-center py-12">
        <h2 className="text-2xl font-semibold text-slate-900 mb-4">Welcome to PathPilot-AI</h2>
        <p className="text-slate-600">Use the sidebar to navigate to Profile or AI Career Chat.</p>
      </div>
    </DashboardLayout>
  );
}
