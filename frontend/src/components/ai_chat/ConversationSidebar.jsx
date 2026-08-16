import React from 'react';
import { MessageSquare, Plus, Trash2, Clock } from 'lucide-react';

export default function ConversationSidebar({
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
  onDeleteAll,
}) {
  return (
    <div className="w-80 border-r border-slate-200 bg-white flex flex-col h-full">
      <div className="p-4 border-b border-slate-200">
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-white hover:bg-indigo-700 transition-colors"
        >
          <Plus size={18} />
          <span>New Chat</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {conversations.length === 0 ? (
          <div className="text-center text-slate-500 py-8">
            <MessageSquare className="mx-auto mb-2 text-slate-400" size={32} />
            <p className="text-sm">No conversations yet</p>
          </div>
        ) : (
          <div className="space-y-2">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className={`group relative rounded-lg border p-3 cursor-pointer transition-colors ${
                  activeConversationId === conv.id
                    ? 'border-indigo-500 bg-indigo-50'
                    : 'border-slate-200 hover:border-slate-300'
                }`}
                onClick={() => onSelectConversation(conv.id)}
              >
                <h4 className="text-sm font-medium text-slate-900 truncate">{conv.title}</h4>
                <div className="flex items-center gap-1 mt-1 text-xs text-slate-500">
                  <Clock size={12} />
                  <span>{new Date(conv.updated_at).toLocaleDateString()}</span>
                  <span className="mx-1">•</span>
                  <span>{conv.message_count} messages</span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteConversation(conv.id);
                  }}
                  className="absolute right-2 top-2 opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-500 transition-opacity"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {conversations.length > 0 && (
        <div className="p-4 border-t border-slate-200">
          <button
            onClick={onDeleteAll}
            className="w-full text-sm text-slate-600 hover:text-red-600 transition-colors"
          >
            Delete all conversations
          </button>
        </div>
      )}
    </div>
  );
}
