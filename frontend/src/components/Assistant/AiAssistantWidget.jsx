import React, { useEffect, useId, useRef, useState } from 'react';
import { Bot, Check, Copy, Send, Sparkles, Trash2, X } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { Badge } from '../ui/Badge';

const MODULE_LABELS = {
  executive: 'Executive Dashboard',
  forensics: 'Revenue Forensics',
  customers: 'Customer Intelligence',
  initiatives: 'Initiative Impact Lab',
  simulator: 'Scenario Simulator',
  evidence: 'Evidence & Decisions',
  admin: 'Users & Datasets',
};

function renderFormattedLines(text) {
  return text.split('\n').map((line, i) => {
    const parts = line.split(/(\*\*[^*]+\*\*)/g);
    return (
      <p key={i} className="chat-line">
        {parts.map((part, j) =>
          part.startsWith('**') && part.endsWith('**') ? (
            <strong key={j}>{part.slice(2, -2)}</strong>
          ) : (
            <React.Fragment key={j}>{part}</React.Fragment>
          )
        )}
      </p>
    );
  });
}

export function AiAssistantWidget({ activeModule, scenarioParams }) {
  const { user } = useAuth();
  const titleId = useId();
  const inputId = useId();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [suggested, setSuggested] = useState([]);
  const [contextInfo, setContextInfo] = useState(null);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState('');
  const [copiedId, setCopiedId] = useState('');

  const listEndRef = useRef(null);
  const abortRef = useRef(null);

  // Reset chat history when user identity changes
  useEffect(() => {
    setMessages([]);
    setError('');
  }, [user?.user_id]);

  // Load module-specific suggestions & safe provider status when panel opens or module changes
  useEffect(() => {
    if (!open) return;
    let active = true;
    api
      .getAssistantContext(activeModule)
      .then((res) => {
        if (!active) return;
        setSuggested(res.suggested_questions || []);
        setContextInfo(res);
      })
      .catch(() => {
        // Keep widget usable even if context refresh fails transiently
      });
    return () => {
      active = false;
    };
  }, [open, activeModule]);

  useEffect(() => {
    listEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, streaming, open]);

  async function sendMessage(textOverride) {
    const trimmed = (textOverride ?? input).trim();
    if (!trimmed || streaming) return;

    setError('');
    if (!textOverride) setInput('');

    const userMsg = {
      id: `u_${Date.now()}`,
      role: 'user',
      content: trimmed,
      module: activeModule,
    };
    const assistantId = `a_${Date.now() + 1}`;
    const placeholderAssistant = {
      id: assistantId,
      role: 'assistant',
      content: '',
      meta: null,
      module: activeModule,
    };

    const historyForApi = messages.slice(-10).map((m) => ({
      role: m.role,
      content: m.content,
    }));

    setMessages((prev) => [...prev, userMsg, placeholderAssistant]);
    setStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await api.streamAssistantChat(
        {
          message: trimmed,
          active_module: activeModule,
          history: historyForApi,
          scenario_params: activeModule === 'simulator' ? scenarioParams : null,
        },
        {
          signal: controller.signal,
          onMeta: (meta) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, meta } : m))
            );
          },
          onDelta: (deltaText) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + deltaText } : m
              )
            );
          },
          onError: (errMsg) => {
            setError(errMsg);
          },
          onDone: () => {
            setStreaming(false);
          },
        }
      );
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err.message || 'Unable to stream response.');
        setMessages((prev) =>
          prev.filter((m) => !(m.id === assistantId && !m.content))
        );
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  }

  function handleClearChat() {
    abortRef.current?.abort();
    setMessages([]);
    setError('');
    setStreaming(false);
  }

  async function handleCopy(msgId, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(msgId);
      setTimeout(() => setCopiedId((curr) => (curr === msgId ? '' : curr)), 1800);
    } catch {
      setError('Clipboard access is unavailable in this browser context.');
    }
  }

  function handleKeyDown(e) {
    if (e.nativeEvent?.isComposing) return;
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  }

  return (
    <>
      <button
        type="button"
        className="assistant-fab"
        aria-expanded={open}
        aria-controls="ri-assistant-panel"
        onClick={() => setOpen((v) => !v)}
      >
        <Bot size={20} aria-hidden="true" />
        <span>AI Assistant</span>
      </button>

      {open && (
        <section
          id="ri-assistant-panel"
          className="assistant-panel"
          role="dialog"
          aria-labelledby={titleId}
        >
          <header className="assistant-header">
            <div style={{ minInlineSize: 0 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                <Sparkles size={16} aria-hidden="true" />
                <h2 id={titleId} className="assistant-title">
                  Revenue Intelligence AI Assistant
                </h2>
              </div>
              <div className="assistant-subtitle">
                Context: <strong>{MODULE_LABELS[activeModule] || activeModule}</strong> ·{' '}
                {contextInfo?.provider?.active_mode === 'gemini_live'
                  ? `Gemini (${contextInfo.provider.model})`
                  : 'Grounded Analytics Mode'}
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <button
                type="button"
                className="assistant-icon-btn"
                onClick={handleClearChat}
                aria-label="Clear conversation"
                title="Clear conversation"
              >
                <Trash2 size={15} aria-hidden="true" />
              </button>
              <button
                type="button"
                className="assistant-icon-btn"
                onClick={() => setOpen(false)}
                aria-label="Close AI Assistant"
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>
          </header>

          <div className="assistant-messages" aria-live="polite">
            {messages.length === 0 && (
              <div className="assistant-welcome">
                <p style={{ margin: '0 0 0.6rem', fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
                  Ask about live Q2–Q3 metrics, revenue forensics, statistical tests, scenario simulations, or decision
                  governance. Responses are strictly read-only and grounded in your active dataset.
                </p>
                {suggested.length > 0 && (
                  <div className="assistant-suggestions">
                    <span className="assistant-suggestions-label">
                      Suggested for {MODULE_LABELS[activeModule] || activeModule}:
                    </span>
                    {suggested.map((q) => (
                      <button
                        key={q}
                        type="button"
                        className="assistant-chip"
                        onClick={() => sendMessage(q)}
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {messages.map((msg) => (
              <article
                key={msg.id}
                className={`chat-bubble ${msg.role === 'user' ? 'chat-user' : 'chat-assistant'}`}
              >
                <div className="chat-bubble-meta">
                  <span>{msg.role === 'user' ? user?.full_name || 'You' : 'AI Assistant'}</span>
                  {msg.role === 'assistant' && msg.content && (
                    <button
                      type="button"
                      className="chat-copy-btn"
                      onClick={() => handleCopy(msg.id, msg.content)}
                      aria-label="Copy response"
                    >
                      {copiedId === msg.id ? (
                        <>
                          <Check size={12} aria-hidden="true" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy size={12} aria-hidden="true" /> Copy
                        </>
                      )}
                    </button>
                  )}
                </div>

                <div className="chat-bubble-body">
                  {msg.content ? (
                    renderFormattedLines(msg.content)
                  ) : (
                    <span className="chat-typing">Analyzing live dataset and retrieving docs…</span>
                  )}
                </div>

                {msg.role === 'assistant' && msg.meta && (
                  <div className="chat-sources">
                    <Badge tone={msg.meta.dataset_is_synthetic ? 'warning' : 'info'}>
                      {msg.meta.dataset_is_synthetic ? 'Synthetic Demo' : 'Imported Data'}
                    </Badge>
                    {msg.meta.sources_used?.length > 0 && (
                      <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        Sources: {msg.meta.sources_used.join(' · ')}
                      </span>
                    )}
                  </div>
                )}
              </article>
            ))}

            {error && (
              <div className="callout negative" role="alert" style={{ fontSize: '0.82rem' }}>
                {error}
              </div>
            )}
            <div ref={listEndRef} />
          </div>

          <form
            className="assistant-input-bar"
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
          >
            <label htmlFor={inputId} className="visually-hidden">
              Ask Revenue Intelligence AI Assistant
            </label>
            <textarea
              id={inputId}
              className="assistant-textarea"
              rows={2}
              maxLength={2000}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={`Ask about ${MODULE_LABELS[activeModule] || 'Revenue Intelligence'}…`}
            />
            <button
              type="submit"
              className="btn btn-primary assistant-send-btn"
              disabled={streaming || !input.trim()}
              aria-label="Send message"
            >
              <Send size={16} aria-hidden="true" />
            </button>
          </form>
        </section>
      )}
    </>
  );
}
