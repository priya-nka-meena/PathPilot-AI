import React from 'react';

export default function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 mb-4">
      <div className="flex gap-1">
        <div className="h-2 w-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
        <div className="h-2 w-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
        <div className="h-2 w-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
      </div>
      <span className="text-sm text-slate-500">AI is thinking...</span>
    </div>
  );
}
