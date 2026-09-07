import React, { useState, useEffect, useRef } from 'react';
import aiChatService from '../services/aiChatService';
import ConversationSidebar from '../components/ai_chat/ConversationSidebar';
import ChatWindow from '../components/ai_chat/ChatWindow';
import ChatInput from '../components/ai_chat/ChatInput';
import SuggestedQuestions from '../components/ai_chat/SuggestedQuestions';

export default function AIChatPage() {
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [suggestedQuestions, setSuggestedQuestions] = useState([]);
  const [error, setError] = useState(null);
  const messagesEndRef = useRef(null);

  // Load conversation history on mount
  useEffect(() => {
    loadConversations();
  }, []);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const loadConversations = async () => {
    try {
      const data = await aiChatService.getConversationHistory();
      setConversations(data);
    } catch (err) {
      console.error('Failed to load conversations:', err);
      setError('Failed to load conversations');
    }
  };

  const loadConversation = async (conversationId) => {
    try {
      setLoading(true);
      const data = await aiChatService.getConversation(conversationId);
      setMessages(data.messages || []);
      setActiveConversationId(conversationId);
    } catch (err) {
      console.error('Failed to load conversation:', err);
      setError('Failed to load conversation');
    } finally {
      setLoading(false);
    }
  };

  const handleSendMessage = async (message) => {
    try {
      setLoading(true);
      setError(null);

      // Add user message to UI immediately
      const userMessage = { role: 'user', content: message, timestamp: new Date().toISOString() };
      setMessages((prev) => [...prev, userMessage]);

      // Send to backend
      const response = await aiChatService.sendMessage(message, activeConversationId);

      // Add AI response to UI
      const aiMessage = {
        role: 'assistant',
        content: response.response,
        jobs: response.jobs || [],
        sources: response.sources || [],
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, aiMessage]);

      // Update conversation ID if new conversation
      if (response.conversation_id && response.conversation_id !== activeConversationId) {
        setActiveConversationId(response.conversation_id);
      }

      // Update suggested questions
      setSuggestedQuestions(response.suggested_questions || []);

      // Reload conversations to update list
      await loadConversations();
    } catch (err) {
      console.error('Failed to send message:', err);
      setError('Failed to send message. Please try again.');
      // Remove the user message if failed
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setLoading(false);
    }
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setMessages([]);
    setSuggestedQuestions([]);
    setError(null);
  };

  const handleSelectConversation = (conversationId) => {
    loadConversation(conversationId);
    setSuggestedQuestions([]);
  };

  const handleDeleteConversation = async (conversationId) => {
    try {
      await aiChatService.deleteConversation(conversationId);
      if (activeConversationId === conversationId) {
        handleNewChat();
      }
      await loadConversations();
    } catch (err) {
      console.error('Failed to delete conversation:', err);
      setError('Failed to delete conversation');
    }
  };

  const handleDeleteAll = async () => {
    if (window.confirm('Are you sure you want to delete all conversations?')) {
      try {
        await aiChatService.deleteAllConversations();
        handleNewChat();
        await loadConversations();
      } catch (err) {
        console.error('Failed to delete all conversations:', err);
        setError('Failed to delete all conversations');
      }
    }
  };

  const handleSuggestedQuestion = (question) => {
    handleSendMessage(question);
  };

  return (
    <div className="flex h-screen bg-slate-50">
      <ConversationSidebar
        conversations={conversations}
        activeConversationId={activeConversationId}
        onSelectConversation={handleSelectConversation}
        onNewChat={handleNewChat}
        onDeleteConversation={handleDeleteConversation}
        onDeleteAll={handleDeleteAll}
      />

      <div className="flex-1 flex flex-col">
        <div className="border-b border-slate-200 bg-white px-6 py-4">
          <h1 className="text-xl font-semibold text-slate-900">AI Career Mentor</h1>
          <p className="text-sm text-slate-600">
            {activeConversationId
              ? 'Continue your conversation'
              : 'Start a new conversation about your career'}
          </p>
        </div>

        {error && (
          <div className="mx-4 mt-4 rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-600">
            {error}
            <button onClick={() => setError(null)} className="ml-2 font-semibold underline">
              Dismiss
            </button>
          </div>
        )}

        <ChatWindow
          messages={messages}
          loading={loading}
          messagesEndRef={messagesEndRef}
        />

        {!loading && suggestedQuestions.length > 0 && (
          <SuggestedQuestions
            questions={suggestedQuestions}
            onSelect={handleSuggestedQuestion}
          />
        )}

        <ChatInput
          onSend={handleSendMessage}
          disabled={loading}
          placeholder="Ask about jobs, skills, career advice..."
        />
      </div>
    </div>
  );
}
