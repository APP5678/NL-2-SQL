import React, { useState, useEffect, useRef } from 'react';
import { 
  Send, Terminal, ChevronRight, 
  Database, Table as TableIcon 
} from 'lucide-react';

const App = () => {
  const [activeTab, setActiveTab] = useState('query');
  const [activeDomain, setActiveDomain] = useState('O2C');
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: 'System initialized. All agents are standing by. I can now display query results and schema metadata.',
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [schemaData, setSchemaData] = useState({ O2C: [], P2P: [], R2R: [] });
  const scrollRef = useRef(null);

  useEffect(() => {
    fetch('http://127.0.0.1:8000/metadata')
      .then(res => res.json())
      .then(data => setSchemaData(data))
      .catch(() => setSchemaData({
        O2C: [
          { table: 'zv_ar_invc_det', domain: 'O2C', description: 'Accounts Receivable Invoice Details' },
          { table: 'zv_contract', domain: 'O2C', description: 'Project Contract Master' },
        ],
        P2P: [
          { table: 'zv_ap_invoice', domain: 'P2P', description: 'Accounts Payable Invoice Details' },
        ],
        R2R: [
          { table: 'zv_gl_accounts', domain: 'R2R', description: 'General Ledger Accounts' },
        ]
      }));
  }, []);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;

    const userQuery = query;
    setMessages(prev => [...prev, { 
      role: 'user', 
      content: userQuery, 
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) 
    }]);
    setQuery('');
    setIsProcessing(true);

    try {
      const response = await fetch('http://127.0.0.1:8000/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: userQuery }),
      });
      const data = await response.json();

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer || (data.results?.length > 0 
          ? `Found ${data.results.length} matching records.` 
          : "Query executed successfully."),
        sql: data.sql || null,
        results: Array.isArray(data.results) && data.results.length > 0 ? data.results : null,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }]);
    } catch (error) {
      setMessages(prev => [...prev, { 
        role: 'assistant', 
        content: "Backend Connection Error. Please ensure the Python API is running on port 8000.", 
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) 
      }]);
    } finally {
      setIsProcessing(false);
    }
  };

  // Domain color config
  const domainConfig = {
    O2C: { color: '#a855f7', bg: 'rgba(168,85,247,0.15)', border: '#a855f7', label: 'Order to Cash' },
    P2P: { color: '#e91e8c', bg: 'rgba(233,30,140,0.15)', border: '#e91e8c', label: 'Procure to Pay' },
    R2R: { color: '#06b6d4', bg: 'rgba(6,182,212,0.15)',  border: '#06b6d4', label: 'Record to Report' },
  };

  return (
    <div className="flex h-screen text-gray-100 font-sans overflow-hidden" style={{background: '#0f0a1a'}}>
      
      {/* ── SIDEBAR ─────────────────────────────────────────────── */}
      <aside className="w-64 flex flex-col p-6" style={{background: '#0f0a1a', borderRight: '1px solid #2d1f4e'}}>
        <div className="flex items-center gap-3 mb-10">
          <img src="/logo.jpg" alt="AutomatonsX Logo" className="w-12 h-12 rounded-xl object-cover"/>
          <div>
            <h1 className="text-xl font-bold text-white uppercase italic">NL2SQL</h1>
            <p className="text-[10px] font-bold tracking-widest uppercase" style={{color: '#c026d3'}}>Multi-Agent V3</p>
          </div>
        </div>

        <nav className="space-y-6">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-widest mb-4" style={{color: '#6b4f8a'}}>Active Agents</p>
            {['Planner', 'Coder', 'Executor', 'Validator'].map(agent => (
              <div key={agent} className="flex items-center gap-2 text-xs py-1.5 text-gray-400 hover:text-white transition-colors cursor-default">
                <ChevronRight size={14} style={{color: '#a855f7'}} /> {agent} Agent
              </div>
            ))}
          </div>
        </nav>

        <div className="mt-auto pt-6 text-[11px] space-y-2" style={{borderTop: '1px solid #2d1f4e'}}>
          <div className="flex justify-between">
            <span style={{color: '#6b4f8a'}}>Env</span>
            <span className="font-bold" style={{color: '#a855f7'}}>UV_ACTIVE</span>
          </div>
          <div className="flex justify-between">
            <span style={{color: '#6b4f8a'}}>DB</span>
            <span className="font-bold" style={{color: '#e91e8c'}}>PG_CONNECTED</span>
          </div>
        </div>
      </aside>

      {/* ── MAIN CONTENT ────────────────────────────────────────── */}
      <main className="flex-1 flex flex-col relative">
        
        {/* ── HEADER ── */}
        <header className="h-16 flex items-center justify-between px-8"
          style={{borderBottom: '1px solid #2d1f4e', background: 'rgba(15,10,26,0.8)', backdropFilter: 'blur(12px)'}}>
          <div className="flex gap-8 h-full">
            <button onClick={() => setActiveTab('query')} className="text-sm font-medium h-full transition-all"
              style={{borderBottom: activeTab === 'query' ? '2px solid #a855f7' : '2px solid transparent',
                      color: activeTab === 'query' ? '#fff' : '#6b4f8a'}}>
              Query Interface
            </button>
            <button onClick={() => setActiveTab('schema')} className="text-sm font-medium h-full transition-all"
              style={{borderBottom: activeTab === 'schema' ? '2px solid #a855f7' : '2px solid transparent',
                      color: activeTab === 'schema' ? '#fff' : '#6b4f8a'}}>
              Schema Viewer
            </button>
          </div>
          <div className="flex items-center gap-2 px-3 py-1 rounded-full"
            style={{background: 'rgba(168,85,247,0.1)', border: '1px solid rgba(168,85,247,0.3)'}}>
            <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{background: '#a855f7'}} />
            <span className="text-[10px] font-bold uppercase" style={{color: '#a855f7'}}>System Ready</span>
          </div>
        </header>

        <div className="flex-1 overflow-hidden relative">
          {activeTab === 'query' ? (
            /* ── CHAT VIEW ── */
            <div className="h-full flex flex-col p-8">
              <div ref={scrollRef} className="flex-1 overflow-y-auto space-y-6 pr-4">
                {messages.map((msg, idx) => (
                  <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className="max-w-[85%] p-5 rounded-2xl"
                      style={msg.role === 'user' 
                        ? {background: 'linear-gradient(135deg, #7c3aed, #c026d3)'}
                        : {background: 'rgba(45,31,78,0.5)', border: '1px solid #2d1f4e'}}>
                      {msg.role === 'assistant' && (
                        <p className="text-[10px] font-bold uppercase tracking-tighter mb-2 flex items-center gap-1" style={{color: '#a855f7'}}>
                          <Terminal size={12}/> Agent Intelligence
                        </p>
                      )}
                      <p className="text-sm leading-relaxed">{msg.content}</p>
                      {msg.sql && (
                        <div className="mt-4">
                          <p className="text-[10px] mb-1 uppercase font-mono" style={{color: '#6b4f8a'}}>SQL Execution:</p>
                          <pre className="p-3 rounded text-[11px] overflow-x-auto whitespace-pre-wrap"
                            style={{background: '#0a0614', border: '1px solid #2d1f4e', color: '#c084fc'}}>
                            {msg.sql}
                          </pre>
                        </div>
                      )}
                      {msg.results && msg.results.length > 0 && (
                        <div className="mt-4 rounded-lg overflow-hidden" style={{border: '1px solid #2d1f4e'}}>
                          <div className="px-4 py-2 flex items-center gap-2" style={{background: 'rgba(168,85,247,0.15)'}}>
                            <Database size={12} style={{color: '#a855f7'}}/>
                            <span className="text-[10px] font-bold uppercase" style={{color: '#a855f7'}}>
                              {msg.results.length} Record{msg.results.length !== 1 ? 's' : ''} Returned
                            </span>
                          </div>
                          <div className="overflow-x-auto">
                            <table className="w-full text-left text-[11px]">
                              <thead style={{background: 'rgba(45,31,78,0.8)'}}>
                                <tr>
                                  {Object.keys(msg.results[0]).map(k => (
                                    <th key={k} className="px-4 py-2 whitespace-nowrap uppercase text-[10px] font-bold"
                                      style={{color: '#9b59b6', borderBottom: '1px solid #2d1f4e'}}>
                                      {k.replace(/_/g, ' ')}
                                    </th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody>
                                {msg.results.map((row, i) => (
                                  <tr key={i} style={{borderBottom: '1px solid #1a1228'}}
                                    onMouseEnter={e => e.currentTarget.style.background='rgba(168,85,247,0.07)'}
                                    onMouseLeave={e => e.currentTarget.style.background='transparent'}>
                                    {Object.values(row).map((v, j) => (
                                      <td key={j} className="px-4 py-2 whitespace-nowrap" style={{color: '#d4b8f0'}}>
                                        {v?.toString() ?? '—'}
                                      </td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}
                      <p className="text-[9px] mt-2" style={{color: '#4a3660'}}>{msg.time}</p>
                    </div>
                  </div>
                ))}
                {isProcessing && (
                  <div className="flex items-center gap-2 text-xs italic" style={{color: '#a855f7'}}>
                    <div className="flex gap-1">
                      <span className="w-1.5 h-1.5 rounded-full animate-bounce" style={{background: '#a855f7', animationDelay:'0ms'}}/>
                      <span className="w-1.5 h-1.5 rounded-full animate-bounce" style={{background: '#c026d3', animationDelay:'150ms'}}/>
                      <span className="w-1.5 h-1.5 rounded-full animate-bounce" style={{background: '#e91e8c', animationDelay:'300ms'}}/>
                    </div>
                    Agents are analyzing schema and generating SQL...
                  </div>
                )}
              </div>

              <div className="mt-6 pt-4" style={{borderTop: '1px solid #1a1228'}}>
                <form onSubmit={handleSend} className="relative max-w-4xl mx-auto">
                  <input type="text" value={query} onChange={(e) => setQuery(e.target.value)}
                    placeholder="Ask about your data..." disabled={isProcessing}
                    className="w-full rounded-xl py-4 pl-6 pr-14 text-sm focus:outline-none transition-all disabled:opacity-50"
                    style={{background: 'rgba(45,31,78,0.4)', border: '1px solid #2d1f4e', color: '#fff'}}
                    onFocus={e => e.target.style.border='1px solid #a855f7'}
                    onBlur={e => e.target.style.border='1px solid #2d1f4e'}/>
                  <button type="submit" disabled={isProcessing}
                    className="absolute right-3 top-2.5 p-2 rounded-lg transition-colors disabled:opacity-50"
                    style={{background: 'linear-gradient(135deg, #7c3aed, #c026d3)'}}>
                    <Send size={18} />
                  </button>
                </form>
              </div>
            </div>

          ) : (
            /* ── SCHEMA VIEW ── */
            <div className="h-full flex flex-col">
              
              {/* ── DOMAIN TABS ── */}
              <div className="flex gap-2 px-8 pt-6 pb-4" style={{borderBottom: '1px solid #2d1f4e'}}>
                {Object.keys(domainConfig).map(domain => {
                  const cfg = domainConfig[domain];
                  const isActive = activeDomain === domain;
                  return (
                    <button key={domain} onClick={() => setActiveDomain(domain)}
                      className="px-5 py-2 rounded-lg text-xs font-bold uppercase tracking-widest transition-all"
                      style={{
                        background: isActive ? cfg.bg : 'rgba(45,31,78,0.3)',
                        border: `1px solid ${isActive ? cfg.border : '#2d1f4e'}`,
                        color: isActive ? cfg.color : '#6b4f8a'
                      }}>
                      {domain}
                      <span className="ml-2 text-[9px] opacity-70">— {cfg.label}</span>
                    </button>
                  );
                })}
              </div>

              {/* ── TABLE CARDS ── */}
              <div className="flex-1 overflow-y-auto p-8">
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {(schemaData[activeDomain] || []).map((item, i) => {
                    const cfg = domainConfig[activeDomain];
                    return (
                      <div key={i} className="p-6 rounded-xl transition-all cursor-default"
                        style={{background: 'rgba(45,31,78,0.3)', border: '1px solid #2d1f4e'}}
                        onMouseEnter={e => e.currentTarget.style.border=`1px solid ${cfg.border}`}
                        onMouseLeave={e => e.currentTarget.style.border='1px solid #2d1f4e'}>
                        <div className="flex justify-between items-start mb-4">
                          <div className="p-2 rounded-lg" style={{background: cfg.bg}}>
                            <TableIcon size={20} style={{color: cfg.color}}/>
                          </div>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded uppercase"
                            style={{background: cfg.bg, color: cfg.color}}>
                            {item.domain}
                          </span>
                        </div>
                        <h3 className="font-mono text-sm text-white mb-2">{item.table}</h3>
                        <p className="text-xs leading-relaxed" style={{color: '#6b4f8a'}}>{item.description}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
};

export default App;