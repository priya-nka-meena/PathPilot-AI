import React from 'react';
import { useRef, useEffect } from 'react';
import MessageBubble from './MessageBubble';
import TypingIndicator from './TypingIndicator';

export default function ChatWindow({ messages, loading, messagesEndRef }) {
  return (
    <div className="flex-1 overflow-y-auto p-4 bg-slate-50">
      {messages.length === 0 && !loading && (
        <div className="flex flex-col items-center justify-center h-full text-center">
          <div className="bg-indigo-100 rounded-full p-4 mb-4">
            <svg className="w-12 h-12 text-indigo-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
            </svg>
          </div>
          <h3 className="text-lg font-semibold text-slate-900 mb-2">Welcome to AI Career Mentor</h3>
          <p className="text-slate-600 max-w-md">
            I'm here to help you with personalized career guidance. Ask me about jobs, skills, learning paths, or any career-related questions.
          </p>
        </div>
      )}

      {messages.map((message, index) => (
        <MessageBubble key={index} message={message} />
      ))}

      {loading && <TypingIndicator />}

      <div ref={messagesEndRef} />
    </div>
  );
}
