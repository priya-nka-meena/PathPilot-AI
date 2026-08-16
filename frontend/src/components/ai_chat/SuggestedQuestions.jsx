import React from 'react';

export default function SuggestedQuestions({ questions, onSelect }) {
  if (!questions || questions.length === 0) return null;

  return (
    <div className="border-t border-slate-200 bg-slate-50 p-4">
      <p className="text-xs font-semibold text-slate-600 mb-2">Suggested questions:</p>
      <div className="flex flex-wrap gap-2">
        {questions.map((question, index) => (
          <button
            key={index}
            onClick={() => onSelect(question)}
            className="text-sm bg-white border border-slate-300 px-3 py-1.5 rounded-full hover:border-indigo-500 hover:text-indigo-600 transition-colors"
          >
            {question}
          </button>
        ))}
      </div>
    </div>
  );
}
