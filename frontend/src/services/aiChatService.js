import api from './api';

const aiChatService = {
  async sendMessage(message, conversationId = null) {
    const res = await api.post('/ai/chat/', {
      message,
      conversation_id: conversationId,
    });
    return res.data;
  },

  async getConversationHistory() {
    const res = await api.get('/ai/chat/history/');
    return res.data;
  },

  async getConversation(conversationId) {
    const res = await api.get(`/ai/chat/${conversationId}/`);
    return res.data;
  },

  async deleteConversation(conversationId) {
    const res = await api.delete(`/ai/chat/${conversationId}/`);
    return res.data;
  },

  async deleteAllConversations() {
    const res = await api.delete('/ai/chat/history/');
    return res.data;
  },
};

export default aiChatService;
