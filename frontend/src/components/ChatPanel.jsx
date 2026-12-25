import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Send, Trash2 } from 'lucide-react';
import { api } from '../api/client';

const INITIAL_MESSAGE = () => ({
  role: 'assistant',
  content:
    'Assalam-o-Alaikum! Welcome to Chancellor Electronics, Saddar Karachi.\nAsk me in English, Roman Urdu, or Urdu about live prices, stock availability, PTA/JV/CPID status, battery health, or product comparisons.',
  time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
  source: null,
});

export default function ChatPanel() {
  const [messages, setMessages] = useState([INITIAL_MESSAGE()]);
  const [inputQuery, setInputQuery] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const chatBottomRef = useRef(null);

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isAsking]);

  const handleSendMessage = async (queryText) => {
    const q = (queryText ?? inputQuery).trim();
    if (!q || isAsking) return;

    setErrorMsg('');
    const userMsg = {
      role: 'user',
      content: q,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!queryText) setInputQuery('');
    setIsAsking(true);

    try {
      const data = await api.chat(q);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: data.answer,
          source: data.source,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } catch (err) {
      const msg = err.message || 'Could not reach Chancellor AI backend.';
      setErrorMsg(msg);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `Maazrat! ${msg}`,
          isError: true,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  };

  const handleClearChat = () => {
    setErrorMsg('');
    setMessages([INITIAL_MESSAGE()]);
  };

  return (
    <div className="chat-container">
      <div className="chat-toolbar">
        <span className="chat-toolbar-note">
          Live SQLite-grounded RAG assistant (informational only; sales &amp; stock updates require Staff Portal)
        </span>
        <button
          type="button"
          className="quick-btn"
          onClick={handleClearChat}
          disabled={isAsking}
          title="Clear conversation"
        >
          <Trash2 size={13} /> Clear Chat
        </button>
      </div>

      {errorMsg && (
        <div className="alert-banner error" role="status" aria-live="polite">
          <AlertTriangle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="chat-messages">
        {messages.map((m, idx) => (
          <div key={idx} className={`message-bubble ${m.role} ${m.isError ? 'is-error' : ''}`}>
            <div className="message-header">
              <span>{m.role === 'user' ? 'Customer' : 'Chancellor AI'}</span>
              <span>{m.time}</span>
            </div>
            <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
            {m.source && (
              <div className="message-source">{m.source}</div>
            )}
          </div>
        ))}
        {isAsking && (
          <div className="message-bubble assistant" role="status" aria-live="polite">
            <div className="message-header">
              <span>Chancellor AI</span>
            </div>
            <div>Searching live inventory &amp; generating response...</div>
          </div>
        )}
        <div ref={chatBottomRef} />
      </div>

      <div className="quick-prompts">
        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', alignSelf: 'center' }}>Try:</span>
        {[
          'iPhone 15 Pro Max ka price kya hai?',
          'Used iPhone 14 Pro battery health?',
          'Samsung phones under 50000?',
          'Compare S24 Ultra and S23 Ultra',
          'Do you have iPhone 15 Plus in stock?',
          'Non-PTA vs JV iPhone 13 difference?',
        ].map((qp) => (
          <button
            key={qp}
            type="button"
            className="quick-btn"
            disabled={isAsking}
            onClick={() => handleSendMessage(qp)}
          >
            {qp}
          </button>
        ))}
      </div>

      <form
        className="chat-input-bar"
        onSubmit={(e) => {
          e.preventDefault();
          handleSendMessage();
        }}
      >
        <label htmlFor="chat-query-input" className="visually-hidden">
          Ask Chancellor AI
        </label>
        <input
          id="chat-query-input"
          name="question"
          type="text"
          className="chat-input"
          placeholder="Ask in English or Roman Urdu about prices, PTA status, battery health, or comparisons..."
          value={inputQuery}
          onChange={(e) => setInputQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && e.nativeEvent?.isComposing) {
              e.preventDefault();
            }
          }}
        />
        <button
          type="submit"
          className="chat-send-btn"
          disabled={isAsking || !inputQuery.trim()}
        >
          <Send size={16} />
          Ask
        </button>
      </form>
    </div>
  );
}
