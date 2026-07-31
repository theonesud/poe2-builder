"use client";

import {
  AlertCircle,
  Bot,
  ChevronLeft,
  ChevronRight,
  MessageSquare,
  Plus,
  RotateCcw,
  Send,
  Square,
  Trash2,
  User,
  X,
} from "lucide-react";
import { Stream } from "openai/streaming";
import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const API = "http://127.0.0.1:8000/api/v1/agent";

interface Message {
  id: string;
  backendId?: string;
  sender: "user" | "agent";
  text: string;
  reasoning?: string;
  isThinking?: boolean;
  timestamp: Date;
  isError?: boolean;
  role?: string;
  toolCalls?: any[];
  toolCallId?: string;
  name?: string;
  duration?: number;
  e2eDuration?: number;
}

interface ChatSummary {
  id: string;
  title: string;
  created_at: string;
}

interface ChatDetail {
  id: string;
  title: string;
  created_at: string;
  messages: {
    id: string;
    role: string;
    content: string;
    thinking?: string;
    tool_calls?: any[];
    tool_call_id?: string;
    name?: string;
    duration?: number;
    created_at: string;
  }[];
}

const WELCOME_MSG: Message = {
  id: "welcome",
  sender: "agent",
  text: "I'm your Path of Exile 2 build assistant. Share your build idea or ask a question, and I'll help you optimize it.",
  timestamp: new Date(),
};

function ToolCard({ item }: { item: any }) {
  const [isOpen, setIsOpen] = useState(false);

  let argsDisplay: string;
  try {
    const args = typeof item.args === "string" ? JSON.parse(item.args) : item.args;
    argsDisplay = args?.query || JSON.stringify(args, null, 2);
  } catch {
    argsDisplay =
      typeof item.args === "object" ? JSON.stringify(item.args, null, 2) : String(item.args);
  }

  let outputDisplay: string | null = null;
  if (item.response?.content != null) {
    try {
      const parsed = JSON.parse(item.response.content);
      outputDisplay = JSON.stringify(parsed, null, 2);
    } catch {
      outputDisplay = item.response.content;
    }
  }

  return (
    <div className="border border-white/[0.06] bg-black/10 rounded-xl overflow-hidden">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 w-full px-3 py-2 text-[11px] font-medium tracking-wide text-muted-foreground/80 bg-white/[0.02] border-b border-white/[0.03] hover:text-foreground transition-colors text-left select-none"
      >
        <span className="size-1.5 rounded-full shrink-0 bg-primary" />
        <span>Tool: {item.name}</span>
        {item.response?.duration != null && (
          <span className="ml-auto text-[10px] text-muted-foreground/60 font-mono">
            {item.response.duration.toFixed(1)}s
          </span>
        )}
        <span
          className={`text-[9px] transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
        >
          ▼
        </span>
      </button>
      {isOpen && (
        <div className="flex flex-col">
          <div className="p-3 pb-0">
            <div className="text-[10px] font-semibold text-muted-foreground/50 uppercase tracking-wider mb-1.5">
              Query
            </div>
            <div className="font-mono text-[11px] text-primary/90 leading-relaxed bg-black/15 overflow-x-auto max-h-[200px] overflow-y-auto rounded border border-white/[0.03] p-2">
              <pre className="whitespace-pre-wrap font-mono">{argsDisplay || "No arguments"}</pre>
            </div>
          </div>
          {outputDisplay != null && (
            <div className="p-3">
              <div className="text-[10px] font-semibold text-muted-foreground/50 uppercase tracking-wider mb-1.5">
                Output
                {item.response?.duration != null && (
                  <span className="ml-2 text-[10px] text-muted-foreground/60 font-mono font-normal normal-case">
                    ({item.response.duration.toFixed(1)}s)
                  </span>
                )}
              </div>
              <div className="font-mono text-[11px] text-primary/90 leading-relaxed bg-black/15 overflow-x-auto max-h-[200px] overflow-y-auto rounded border border-white/[0.03] p-2">
                <pre className="whitespace-pre-wrap font-mono">{outputDisplay}</pre>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const MessageItem = memo(
  ({ msg, onDeleteMessage }: { msg: any; onDeleteMessage: (id: string) => void }) => {
    return (
      <div
        data-msg-id={msg.id}
        className={`flex gap-2 sm:gap-3 w-fit max-w-[96%] sm:max-w-[85%] ${
          msg.sender === "user"
            ? "ml-auto flex-row-reverse animate-message-user"
            : "animate-message-agent"
        }`}
      >
        <div
          className={`hidden sm:flex flex-none size-8 items-center justify-center border rounded-full ${
            msg.sender === "user"
              ? "bg-accent/10 border-accent/30 text-accent"
              : msg.isError
                ? "bg-primary/10 border-primary/30 text-primary"
                : "bg-primary/10 border-primary/30 text-primary"
          }`}
        >
          {msg.sender === "user" ? <User className="size-4" /> : <Bot className="size-4" />}
        </div>
        <div
          className={`relative group p-3 text-sm leading-relaxed border backdrop-blur-sm w-full min-w-0 break-words ${
            msg.sender === "user"
              ? "bg-accent/10 border-accent/20 text-foreground rounded-2xl rounded-tr-sm"
              : msg.isError
                ? "bg-primary/5 border-primary/20 text-primary rounded-2xl rounded-tl-sm"
                : "bg-white/[0.03] border-white/[0.06] text-foreground rounded-2xl rounded-tl-sm"
          }`}
        >
          {msg.isError ? (
            <div className="flex items-start gap-2.5 text-primary">
              <AlertCircle className="size-4 shrink-0 mt-0.5" />
              <div className="flex flex-col gap-1">
                <div className="text-primary font-semibold text-xs tracking-wider uppercase">
                  Service Error
                </div>
                <p className="text-xs text-primary/80 leading-relaxed">{msg.text}</p>
              </div>
            </div>
          ) : msg.sender === "user" ? (
            <span className="whitespace-pre-wrap">{msg.text}</span>
          ) : (
            <>
              {msg.thinkingItems && msg.thinkingItems.length > 0 ? (
                <div className="mb-3 border border-white/[0.06] bg-white/[0.01] rounded-xl overflow-hidden">
                  <details className="group cursor-pointer max-h-[400px] overflow-y-auto">
                    <summary className="sticky top-0 z-10 flex items-center justify-between px-3 py-2 text-[11px] font-medium tracking-wide text-muted-foreground/80 bg-card border-b border-white/[0.03] hover:text-foreground transition-colors select-none list-none">
                      <div className="flex items-center gap-2">
                        {msg.isThinking ? (
                          <span className="inline-block size-4">
                            <span className="block size-4 border-2 border-primary/30 border-t-primary rounded-full animate-spin" />
                          </span>
                        ) : (
                          <span className="size-1.5 rounded-sm bg-muted" />
                        )}
                        <span>
                          {(() => {
                            const lastItem = msg.thinkingItems[msg.thinkingItems.length - 1];
                            if (
                              msg.isThinking &&
                              lastItem &&
                              lastItem.type === "tool_call" &&
                              !lastItem.response
                            ) {
                              return `Running tool: ${lastItem.name}`;
                            }
                            for (let i = msg.thinkingItems.length - 1; i >= 0; i--) {
                              const item = msg.thinkingItems[i];
                              if (item.type === "reasoning" && item.text) {
                                const line = item.text
                                  .split("\n")
                                  .reverse()
                                  .find((l: string) => {
                                    const t = l.trim();
                                    return /^#+\s+/.test(t) || /^\*\*([^*]+)\*\*$/.test(t);
                                  })
                                  ?.trim();
                                if (line) {
                                  return line.startsWith("#")
                                    ? line.replace(/^#+\s+/, "")
                                    : line.replace(/^\*\*|\*\*$/g, "");
                                }
                              }
                            }
                            return "Thinking";
                          })()}
                          {typeof msg.duration === "number" && (
                            <span className="ml-1.5 text-[10px] text-muted-foreground/60 font-mono">
                              ({msg.duration.toFixed(1)}s)
                            </span>
                          )}
                        </span>
                      </div>
                      <span className="text-[9px] ml-2 transition-transform duration-200 group-open:rotate-180">
                        ▼
                      </span>
                    </summary>
                    <div className="p-3 text-xs text-muted-foreground/70 leading-relaxed bg-black/10 flex flex-col gap-3">
                      {msg.thinkingItems.map((item: any, idx: number) => {
                        if (item.type === "reasoning") {
                          return (
                            <ReactMarkdown
                              key={item.id || `reasoning-${idx}`}
                              remarkPlugins={[remarkGfm]}
                              components={{
                                p: ({ children, ...props }: any) => (
                                  <p className="mb-2 last:mb-0 text-muted-foreground/75" {...props}>
                                    {children}
                                  </p>
                                ),
                                ul: ({ children, ...props }: any) => (
                                  <ul
                                    className="list-disc pl-4 mb-2 space-y-1 text-muted-foreground/75"
                                    {...props}
                                  >
                                    {children}
                                  </ul>
                                ),
                                ol: ({ children, ...props }: any) => (
                                  <ol
                                    className="list-decimal pl-4 mb-2 space-y-1 text-muted-foreground/75"
                                    {...props}
                                  >
                                    {children}
                                  </ol>
                                ),
                                li: ({ children, ...props }: any) => (
                                  <li className="mb-0.5" {...props}>
                                    {children}
                                  </li>
                                ),
                                code: ({ className, children, ...props }: any) => (
                                  <code
                                    className="bg-white/5 px-1 py-0.5 rounded text-[10px] font-mono text-primary/90"
                                    {...props}
                                  >
                                    {children}
                                  </code>
                                ),
                              }}
                            >
                              {item.text}
                            </ReactMarkdown>
                          );
                        }
                        if (item.type === "tool_call") {
                          return <ToolCard key={`call-${item.id}`} item={item} />;
                        }
                        if (item.type === "tool_response") {
                          return (
                            <div
                              key={`resp-${item.id}`}
                              className="flex flex-col gap-2 border border-dashed border-white/10 p-3 bg-card/40 rounded-xl"
                            >
                              <div className="flex items-center justify-between border-b border-white/5 pb-1">
                                <span className="font-semibold text-accent text-[11px] uppercase tracking-wider">
                                  Tool Response: {item.name}
                                </span>
                                {typeof item.duration === "number" && (
                                  <span className="text-[10px] text-muted-foreground/60 font-mono">
                                    {item.duration.toFixed(1)}s
                                  </span>
                                )}
                              </div>
                              <details className="group cursor-pointer">
                                <summary className="text-[11px] text-muted-foreground/80 hover:text-foreground transition-colors select-none">
                                  View Output Data
                                </summary>
                                <div className="mt-2 p-2 bg-black/20 rounded border border-white/5 max-h-60 overflow-y-auto font-mono text-[11px] whitespace-pre-wrap text-muted-foreground/90">
                                  {(() => {
                                    try {
                                      const parsed = JSON.parse(item.content);
                                      return JSON.stringify(parsed, null, 2);
                                    } catch {
                                      return item.content;
                                    }
                                  })()}
                                </div>
                              </details>
                            </div>
                          );
                        }
                        return null;
                      })}
                    </div>
                  </details>
                </div>
              ) : msg.isThinking ? (
                <div className="mb-3 border border-white/[0.06] bg-white/[0.01] rounded-xl overflow-hidden">
                  <div className="flex items-center gap-2 px-3 py-2 text-[11px] font-medium tracking-wide text-muted-foreground/80 bg-white/[0.02]">
                    <span className="inline-block size-4">
                      <span className="block size-4 border-2 border-primary/30 border-t-primary rounded-full animate-spin" />
                    </span>
                    <span>
                      Thinking
                      {typeof msg.duration === "number" && (
                        <span className="ml-1.5 text-[10px] text-muted-foreground/60 font-mono">
                          ({msg.duration.toFixed(1)}s)
                        </span>
                      )}
                    </span>
                  </div>
                </div>
              ) : null}

              {msg.text && (
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    h1: ({ children, ...props }: any) => (
                      <h1
                        className="text-base font-bold mt-4 mb-2 first:mt-0 text-foreground"
                        {...props}
                      >
                        {children}
                      </h1>
                    ),
                    h2: ({ children, ...props }: any) => (
                      <h2
                        className="text-sm font-bold mt-3 mb-2 first:mt-0 text-foreground"
                        {...props}
                      >
                        {children}
                      </h2>
                    ),
                    h3: ({ children, ...props }: any) => (
                      <h3
                        className="text-xs font-bold mt-2 mb-1 first:mt-0 text-foreground"
                        {...props}
                      >
                        {children}
                      </h3>
                    ),
                    p: ({ children, ...props }: any) => (
                      <p
                        className="mb-2 last:mb-0 text-foreground/90 whitespace-pre-wrap"
                        {...props}
                      >
                        {children}
                      </p>
                    ),
                    ul: ({ children, ...props }: any) => (
                      <ul className="list-disc pl-4 mb-2 space-y-1 text-foreground/90" {...props}>
                        {children}
                      </ul>
                    ),
                    ol: ({ children, ...props }: any) => (
                      <ol
                        className="list-decimal pl-4 mb-2 space-y-1 text-foreground/90"
                        {...props}
                      >
                        {children}
                      </ol>
                    ),
                    li: ({ children, ...props }: any) => (
                      <li className="mb-0.5" {...props}>
                        {children}
                      </li>
                    ),
                    a: ({ href, children, ...props }: any) => (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-primary hover:underline font-semibold"
                        {...props}
                      >
                        {children}
                      </a>
                    ),
                    table: ({ children, ...props }: any) => (
                      <div className="overflow-x-auto my-3 border border-white/10 rounded-lg">
                        <table className="w-full text-left border-collapse text-xs" {...props}>
                          {children}
                        </table>
                      </div>
                    ),
                    thead: ({ children, ...props }: any) => (
                      <thead className="bg-white/5 border-b border-white/10" {...props}>
                        {children}
                      </thead>
                    ),
                    th: ({ children, ...props }: any) => (
                      <th className="px-3 py-2 font-semibold text-foreground" {...props}>
                        {children}
                      </th>
                    ),
                    td: ({ children, ...props }: any) => (
                      <td
                        className="px-3 py-2 border-b border-white/5 text-foreground/80"
                        {...props}
                      >
                        {children}
                      </td>
                    ),
                    tr: ({ children, ...props }: any) => (
                      <tr className="hover:bg-white/[0.02] transition-colors" {...props}>
                        {children}
                      </tr>
                    ),
                    code: ({ className, children, ...props }: any) => {
                      const match = /language-(\w+)/.exec(className || "");
                      return !match ? (
                        <code
                          className="bg-white/10 px-1.5 py-0.5 rounded text-[11px] font-mono font-medium text-primary"
                          {...props}
                        >
                          {children}
                        </code>
                      ) : (
                        <pre className="bg-black/40 border border-white/5 p-3 rounded-lg my-2 overflow-x-auto">
                          <code
                            className={`${className} text-xs font-mono block text-foreground`}
                            {...props}
                          >
                            {children}
                          </code>
                        </pre>
                      );
                    },
                  }}
                >
                  {msg.text}
                </ReactMarkdown>
              )}

              {typeof msg.e2eDuration === "number" && (
                <div className="text-[10px] text-muted-foreground/40 font-mono text-right mt-2 border-t border-white/[0.03] pt-1">
                  Total: {msg.e2eDuration.toFixed(1)}s
                </div>
              )}
            </>
          )}
          {msg.sender === "user" && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onDeleteMessage(msg.id);
              }}
              className="absolute -top-2 -right-2 size-6 flex items-center justify-center rounded-full bg-background border border-white/[0.06] text-muted-foreground/40 hover:text-primary opacity-0 group-hover:opacity-100 transition-opacity shadow-sm cursor-pointer"
              title="Revert"
            >
              <RotateCcw className="size-3" />
            </button>
          )}
        </div>
      </div>
    );
  }
);

const SidebarChatItem = memo(
  ({
    chat,
    isActive,
    isRunning,
    onSelect,
    onDelete,
  }: {
    chat: ChatSummary;
    isActive: boolean;
    isRunning: boolean;
    onSelect: (id: string) => void;
    onDelete: (id: string) => void;
  }) => {
    return (
      <div
        onClick={() => {
          if (!isRunning) {
            onSelect(chat.id);
          }
        }}
        className={`flex items-center gap-1 px-3 py-2.5 text-left text-sm hover:bg-accent/10 border rounded-xl transition-colors group cursor-pointer ${
          isActive
            ? "border-primary/30 bg-primary/10"
            : "border-transparent hover:border-white/[0.06] hover:bg-primary/10 hover:text-primary"
        }`}
      >
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <MessageSquare className="size-4 text-muted-foreground group-hover:text-primary shrink-0" />
          <span className="truncate flex-1 text-muted-foreground group-hover:text-foreground">
            {chat.title}
          </span>
        </div>
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onDelete(chat.id);
          }}
          className="shrink-0 size-6 flex items-center justify-center text-muted-foreground/40 hover:text-primary opacity-0 group-hover:opacity-100 transition-all"
          title="Delete chat"
        >
          <Trash2 className="size-3.5" />
        </button>
      </div>
    );
  }
);

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([WELCOME_MSG]);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [chatId, setChatId] = useState<string | null>(null);
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const [confirmConfig, setConfirmConfig] = useState<{
    isOpen: boolean;
    title: string;
    message: string;
    onConfirm: () => void;
  } | null>(null);
  const initRef = useRef(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const isAbortedRef = useRef(false);
  const currentAgentMsgIdRef = useRef<string | null>(null);
  const lastChatIdRef = useRef<string | null>(null);
  const wasRunningRef = useRef(false);
  const lastScrolledUserMsgIdRef = useRef<string | null>(null);
  const userMsgAtTopRef = useRef<boolean>(false);

  useEffect(() => {
    if (typeof window !== "undefined" && window.innerWidth < 768) {
      setIsSidebarOpen(false);
    }
  }, []);

  useEffect(() => {
    if (wasRunningRef.current && !isRunning) {
      inputRef.current?.focus();
    }
    wasRunningRef.current = isRunning;
  }, [isRunning]);

  useEffect(() => {
    const el = inputRef.current;
    if (el && input !== undefined) {
      el.style.height = "auto";
      el.style.height = `${Math.min(el.scrollHeight, 128)}px`;
    }
  }, [input]);

  const fetchChats = useCallback(async () => {
    try {
      const res = await fetch(`${API}/chats`);
      const data = await res.json();
      setChats(data);
      return data;
    } catch (e) {
      console.error("Failed to fetch chats", e);
      return [];
    }
  }, []);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el || messages.length === 0) return;

    const isChatChanged = chatId !== lastChatIdRef.current;
    lastChatIdRef.current = chatId;

    if (isChatChanged) {
      lastScrolledUserMsgIdRef.current = null;
      userMsgAtTopRef.current = false;
      el.scrollTop = el.scrollHeight;
      return;
    }

    const lastUserMsg = [...messages].reverse().find((msg) => msg.sender === "user");
    if (lastUserMsg) {
      if (lastScrolledUserMsgIdRef.current !== lastUserMsg.id) {
        lastScrolledUserMsgIdRef.current = lastUserMsg.id;
        userMsgAtTopRef.current = false;
      }

      if (!userMsgAtTopRef.current) {
        const msgEl = el.querySelector(`[data-msg-id="${lastUserMsg.id}"]`);
        if (msgEl) {
          const target =
            msgEl.getBoundingClientRect().top - el.getBoundingClientRect().top + el.scrollTop - 12;
          if (target - el.scrollTop > 1) {
            el.scrollTo({ top: target, behavior: "smooth" });
          } else {
            userMsgAtTopRef.current = true;
          }
        }
      }
    }
  }, [messages, chatId]);

  const handleSelectChat = useCallback(async (id: string) => {
    try {
      const res = await fetch(`${API}/chats/${id}`);
      const chat: ChatDetail = await res.json();
      setChatId(chat.id);
      const msgs: Message[] = chat.messages.map((m) => ({
        id: crypto.randomUUID(),
        backendId: m.id,
        sender: (m.role === "user" ? "user" : "agent") as "user" | "agent",
        text: m.content || "",
        reasoning: m.thinking,
        role: m.role,
        toolCalls: m.tool_calls,
        toolCallId: m.tool_call_id,
        name: m.name,
        duration: m.duration,
        timestamp: new Date(m.created_at),
      }));

      let lastUserTs: Date | null = null;
      for (let i = 0; i < msgs.length; i++) {
        const msg = msgs[i];
        if (msg.sender === "user") {
          lastUserTs = msg.timestamp;
        } else if (msg.sender === "agent" && lastUserTs) {
          const next = msgs[i + 1];
          if (!next || next.sender === "user") {
            msg.e2eDuration = (msg.timestamp.getTime() - lastUserTs.getTime()) / 1000;
          }
        }
      }

      setMessages([WELCOME_MSG, ...msgs]);
    } catch (e) {
      console.error("Failed to fetch chat", e);
    }
  }, []);

  const isCurrentChatEmpty = messages.length === 1 && messages[0]?.id === "welcome";

  const handleNewChat = useCallback(async () => {
    const existingEmpty = chats.find((c) => c.title === "New Chat");
    if (existingEmpty) {
      if (existingEmpty.id !== chatId) {
        handleSelectChat(existingEmpty.id);
      }
      return;
    }
    try {
      const res = await fetch(`${API}/chats`, { method: "POST" });
      const chat = await res.json();
      setChatId(chat.id);
      setMessages([WELCOME_MSG]);
      fetchChats();
    } catch (e) {
      console.error("Failed to create chat", e);
    }
  }, [chats, chatId, handleSelectChat, fetchChats]);

  useEffect(() => {
    if (initRef.current) return;
    initRef.current = true;
    fetchChats().then((fetched) => {
      if (fetched.length > 0) {
        handleSelectChat(fetched[0].id);
      } else {
        handleNewChat();
      }
    });
  }, [handleSelectChat, handleNewChat, fetchChats]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSend = async () => {
    if (!input.trim() || !chatId || isRunning) return;
    const e2eStart = Date.now();
    setIsRunning(true);
    isAbortedRef.current = false;

    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        sender: "user",
        text: input,
        timestamp: new Date(),
      },
    ]);
    const currentInput = input;
    setInput("");
    if (inputRef.current) {
      inputRef.current.style.height = "auto";
    }
    setIsTyping(true);

    if (isCurrentChatEmpty) {
      const words = currentInput.split(/\s+/);
      const preview = words.slice(0, 6).join(" ") + (words.length > 6 ? "..." : "");
      setChats((prev) => prev?.map((c) => (c.id === chatId ? { ...c, title: preview } : c)));
    }

    try {
      const controller = new AbortController();
      abortControllerRef.current = controller;

      const response = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          chat_id: chatId,
          message: currentInput,
        }),
      });

      if (!response.ok) throw new Error();
      if (isAbortedRef.current) throw new Error("aborted");

      setIsTyping(false);
      const agentMsgId = crypto.randomUUID();
      currentAgentMsgIdRef.current = agentMsgId;
      setMessages((prev) => [
        ...prev,
        {
          id: agentMsgId,
          sender: "agent",
          text: "",
          isThinking: true,
          timestamp: new Date(),
        },
      ]);

      const stream = Stream.fromSSEResponse<any>(response, controller);
      let currentAgentMsgId = agentMsgId;
      let fullText = "";
      let fullReasoning = "";
      for await (const chunk of stream) {
        if (isAbortedRef.current) {
          controller.abort();
          break;
        }
        if (chunk.error) {
          const targetId = currentAgentMsgId;
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === targetId
                ? { ...msg, text: chunk.error, isError: true, isThinking: false }
                : msg
            )
          );
          break;
        }
        const delta = chunk.choices[0]?.delta;
        if (delta?.title) {
          setChats((prev) =>
            prev?.map((c) => (c.id === chatId ? { ...c, title: delta.title } : c))
          );
        }
        if (delta?.user_message_id) {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.sender === "user" && !msg.backendId
                ? { ...msg, backendId: delta.user_message_id }
                : msg
            )
          );
        }
        if (delta?.assistant_message_id) {
          setMessages((prev) => {
            const target = [...prev].reverse().find((m) => m.sender === "agent" && !m.backendId);
            if (!target) return prev;
            return prev.map((msg) =>
              msg.id === target.id ? { ...msg, backendId: delta.assistant_message_id } : msg
            );
          });
        }
        if (delta?.reasoning_content) {
          fullReasoning += delta.reasoning_content;
          const targetId = currentAgentMsgId;
          const r = fullReasoning;
          setMessages((prev) =>
            prev.map((msg) => (msg.id === targetId ? { ...msg, reasoning: r } : msg))
          );
        }
        if (delta?.thinking_duration != null) {
          const targetId = currentAgentMsgId;
          const d = delta.thinking_duration;
          setMessages((prev) =>
            prev.map((msg) => (msg.id === targetId ? { ...msg, duration: d } : msg))
          );
        }
        if (delta?.e2e_duration != null) {
          const targetId = currentAgentMsgId;
          const d = delta.e2e_duration;
          setMessages((prev) =>
            prev.map((msg) => (msg.id === targetId ? { ...msg, e2eDuration: d } : msg))
          );
        }
        if (delta?.content) {
          fullText += delta.content;
          const targetId = currentAgentMsgId;
          const t = fullText;
          setMessages((prev) =>
            prev.map((msg) => (msg.id === targetId ? { ...msg, text: t } : msg))
          );
        }
        if (delta?.tool_call) {
          const targetId = currentAgentMsgId;
          const tc = delta.tool_call;
          setMessages((prev) =>
            prev.map((msg) => {
              if (msg.id === targetId) {
                const currentCalls = msg.toolCalls || [];
                return { ...msg, toolCalls: [...currentCalls, tc] };
              }
              return msg;
            })
          );
        }
        if (delta?.tool_response) {
          const tr = delta.tool_response;
          const targetId = currentAgentMsgId;
          setMessages((prev) =>
            prev.map((msg) => (msg.id === targetId ? { ...msg, isThinking: false } : msg))
          );

          const toolMsgId = crypto.randomUUID();
          setMessages((prev) => [
            ...prev,
            {
              id: toolMsgId,
              sender: "agent",
              role: "tool",
              name: tr.name,
              toolCallId: tr.id,
              text: typeof tr.content === "string" ? tr.content : JSON.stringify(tr.content),
              duration: tr.duration,
              timestamp: new Date(),
            },
          ]);

          const nextAgentMsgId = crypto.randomUUID();
          currentAgentMsgId = nextAgentMsgId;
          currentAgentMsgIdRef.current = nextAgentMsgId;
          fullText = "";
          fullReasoning = "";
          setMessages((prev) => [
            ...prev,
            {
              id: nextAgentMsgId,
              sender: "agent",
              text: "",
              isThinking: true,
              timestamp: new Date(),
            },
          ]);
        }
      }
      if (isAbortedRef.current) {
        const stoppedId = currentAgentMsgIdRef.current;
        if (stoppedId) {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === stoppedId
                ? {
                    ...msg,
                    isThinking: false,
                    text: msg.text || msg.reasoning ? msg.text : "(stopped)",
                  }
                : msg
            )
          );
        }
      } else {
        const finalId = currentAgentMsgId;
        const e2eDuration = (Date.now() - e2eStart) / 1000;
        setMessages((prev) =>
          prev.map((msg) => (msg.id === finalId ? { ...msg, isThinking: false, e2eDuration } : msg))
        );
      }
      fetchChats();
    } catch (e: any) {
      if (e.name === "AbortError" || isAbortedRef.current) {
        const stoppedId = currentAgentMsgIdRef.current;
        if (stoppedId) {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === stoppedId
                ? {
                    ...msg,
                    isThinking: false,
                    text: msg.text || msg.reasoning ? msg.text : "(stopped)",
                  }
                : msg
            )
          );
        }
      } else {
        console.error("Chat stream failed", e);
        setIsTyping(false);
        setMessages((prev) => [
          ...prev,
          {
            id: crypto.randomUUID(),
            sender: "agent",
            text: "Failed to connect. Please check your connection or try again later.",
            timestamp: new Date(),
            isError: true,
          },
        ]);
      }
    } finally {
      setIsRunning(false);
      setIsTyping(false);
      abortControllerRef.current = null;
    }
  };

  const handleStop = () => {
    isAbortedRef.current = true;
    currentAgentMsgIdRef.current = null;
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  };

  const handleDeleteChat = useCallback(
    async (id: string) => {
      if (isRunning) return;
      setConfirmConfig({
        isOpen: true,
        title: "Delete Chat",
        message: "Are you sure you want to delete this chat?",
        onConfirm: async () => {
          const wasCurrent = chatId === id;
          try {
            await fetch(`${API}/chats/${id}`, { method: "DELETE" });
            const remaining = chats.filter((c) => c.id !== id);
            setChats(remaining);
            if (wasCurrent) {
              if (remaining.length > 0) {
                await handleSelectChat(remaining[0].id);
              } else {
                await handleNewChat();
              }
            }
          } catch (e) {
            console.error("Failed to delete chat", e);
          }
        },
      });
    },
    [isRunning, chatId, chats, handleSelectChat, handleNewChat]
  );

  const handleDeleteMessage = useCallback(
    async (msgId: string) => {
      if (isRunning) return;
      const msg = messages.find((m) => m.id === msgId);
      if (!msg?.backendId || !chatId) return;

      setConfirmConfig({
        isOpen: true,
        title: "Revert Conversation",
        message:
          "Are you sure you want to revert to this point? This will delete this message and all subsequent messages.",
        onConfirm: async () => {
          const idx = messages.findIndex((m) => m.id === msgId);
          setMessages((prev) => prev.slice(0, idx));
          setInput(msg.text);
          if (inputRef.current) {
            setTimeout(() => {
              if (inputRef.current) {
                inputRef.current.style.height = "auto";
                inputRef.current.style.height = `${Math.min(inputRef.current.scrollHeight, 128)}px`;
                inputRef.current.focus();
              }
            }, 0);
          }

          try {
            await fetch(`${API}/chats/${chatId}/messages/${msg.backendId}`, { method: "DELETE" });
          } catch (e) {
            console.error("Failed to delete message", e);
            await handleSelectChat(chatId);
          }
        },
      });
    },
    [isRunning, messages, chatId, handleSelectChat]
  );

  const groupedMessages = useMemo(() => {
    const grouped: any[] = [];
    let currentAgentGroup: any = null;

    for (const msg of messages) {
      if (msg.id === "welcome") {
        grouped.push({
          id: "welcome",
          sender: "agent",
          thinkingItems: [],
          text: msg.text,
        });
        continue;
      }

      if (msg.sender === "user") {
        currentAgentGroup = null;
        grouped.push(msg);
      } else {
        if (!currentAgentGroup) {
          currentAgentGroup = {
            id: msg.id,
            sender: "agent",
            thinkingItems: [],
            text: "",
            isThinking: msg.isThinking,
            isError: msg.isError,
            duration: 0,
          };
          grouped.push(currentAgentGroup);
        }

        if (msg.role === "tool") {
          const tcId = msg.toolCallId || msg.id;
          const existingCall = currentAgentGroup.thinkingItems.find(
            (item: any) => item.type === "tool_call" && item.id === tcId
          );
          if (existingCall) {
            existingCall.response = {
              content: msg.text,
              duration: msg.duration,
            };
          } else {
            currentAgentGroup.thinkingItems.push({
              type: "tool_response",
              name: msg.name || "unknown",
              content: msg.text,
              duration: msg.duration,
              id: tcId,
            });
          }
        } else {
          if (msg.isError) {
            currentAgentGroup.isError = true;
            currentAgentGroup.text = msg.text;
          }
          if (msg.reasoning) {
            const lastItem =
              currentAgentGroup.thinkingItems[currentAgentGroup.thinkingItems.length - 1];
            if (lastItem && lastItem.type === "reasoning") {
              lastItem.text = msg.reasoning;
              lastItem.isThinking = msg.isThinking;
            } else {
              currentAgentGroup.thinkingItems.push({
                type: "reasoning",
                text: msg.reasoning,
                isThinking: msg.isThinking,
                id: `reasoning-${msg.id}-${currentAgentGroup.thinkingItems.length}`,
              });
            }
          }

          const toolCallsParsed = msg.toolCalls;
          if (toolCallsParsed && Array.isArray(toolCallsParsed) && toolCallsParsed.length > 0) {
            toolCallsParsed.forEach((tc: any, idx: number) => {
              const tcId = tc.id || tc.toolCallId || `${msg.id}-tc-${idx}`;
              const existing = currentAgentGroup.thinkingItems.find(
                (item: any) => item.type === "tool_call" && item.id === tcId
              );
              if (!existing) {
                currentAgentGroup.thinkingItems.push({
                  type: "tool_call",
                  name: tc.function?.name || tc.name || "Unknown Tool",
                  args: tc.function?.arguments || tc.arguments || tc.args || "",
                  id: tcId,
                });
              } else {
                existing.args = tc.function?.arguments || tc.arguments || tc.args || "";
              }
            });
          }

          if (msg.text) {
            currentAgentGroup.text = msg.text;
          }
          if (msg.duration) {
            currentAgentGroup.duration = (currentAgentGroup.duration || 0) + msg.duration;
          }
          if (msg.e2eDuration != null) {
            currentAgentGroup.e2eDuration = msg.e2eDuration;
          }
          if (msg.isThinking !== undefined) {
            currentAgentGroup.isThinking = msg.isThinking;
          }
        }
      }
    }
    return grouped;
  }, [messages]);

  const messageListJSX = useMemo(() => {
    return (
      <div className="flex flex-col gap-4">
        {groupedMessages.map((msg) => (
          <MessageItem key={msg.id} msg={msg} onDeleteMessage={handleDeleteMessage} />
        ))}

        {isTyping && (
          <div className="flex gap-2 sm:gap-3 max-w-[96%] sm:max-w-[85%]">
            <div className="hidden sm:flex flex-none size-8 items-center justify-center border bg-primary/10 border-primary/30 text-primary rounded-full">
              <Bot className="size-4" />
            </div>
            <div className="p-3 text-sm leading-relaxed border bg-white/[0.03] border-white/[0.06] text-muted-foreground flex gap-1.5 items-center backdrop-blur-sm rounded-2xl rounded-tl-sm h-[42px] min-w-[50px] justify-center">
              <span className="inline-block size-4">
                <span className="block size-4 border-2 border-primary/30 border-t-primary rounded-full animate-spin" />
              </span>
            </div>
          </div>
        )}
      </div>
    );
  }, [groupedMessages, isTyping, handleDeleteMessage]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSelectSidebarChat = useCallback(
    (id: string) => {
      handleSelectChat(id);
      if (typeof window !== "undefined" && window.innerWidth < 768) {
        setIsSidebarOpen(false);
      }
    },
    [handleSelectChat]
  );

  const sidebarChatsJSX = useMemo(() => {
    return chats.map((chat) => (
      <SidebarChatItem
        key={chat.id}
        chat={chat}
        isActive={chat.id === chatId}
        isRunning={isRunning}
        onSelect={handleSelectSidebarChat}
        onDelete={handleDeleteChat}
      />
    ));
  }, [chats, chatId, isRunning, handleSelectSidebarChat, handleDeleteChat]);

  return (
    <div className="min-h-screen bg-background pt-4 lg:pt-12 pb-0 px-4 md:px-12 relative overflow-hidden">
      {isSidebarOpen && (
        <div
          onClick={() => setIsSidebarOpen(false)}
          className="md:hidden fixed inset-0 z-50 bg-black/60 backdrop-blur-sm"
        />
      )}

      <div
        className={`md:hidden fixed inset-y-0 right-0 z-50 w-64 p-6 border-l border-white/[0.06] bg-card/98 backdrop-blur-md flex flex-col transition-transform duration-300 h-screen ${
          isSidebarOpen ? "translate-x-0" : "translate-x-full"
        }`}
      >
        <div className="flex justify-end mb-4">
          <button
            type="button"
            onClick={() => setIsSidebarOpen(false)}
            className="flex items-center justify-center size-8 text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
          >
            <X className="size-5" />
          </button>
        </div>
        <div className="flex flex-col gap-2 flex-1 overflow-y-auto no-scrollbar">
          <button
            onClick={handleNewChat}
            disabled={isCurrentChatEmpty}
            className="w-full bg-primary hover:bg-primary/90 text-background font-semibold rounded-xl h-10 mb-4 cursor-pointer flex gap-2 items-center justify-center text-sm disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Plus className="size-4" />
            <span>New Chat</span>
          </button>

          {sidebarChatsJSX}
        </div>
      </div>

      <main className="mx-auto max-w-7xl h-[calc(100vh-1rem)] lg:h-[calc(100vh-3rem)] flex flex-col gap-0 relative z-10">
        <header className="pb-6 border-b border-border shrink-0 md:flex md:items-center md:justify-between">
          <div className="hidden md:flex items-center gap-3">
            <div className="flex-none">
              <div className="size-11 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center">
                <Bot className="size-5 text-primary" />
              </div>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="text-xs tracking-[0.25em] uppercase text-primary/70">
                Poe2 Builder
              </span>
              <h1 className="text-lg font-bold text-foreground">Build Assistant</h1>
            </div>
          </div>
          <div className="md:hidden flex flex-col gap-2">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setIsSidebarOpen(true)}
                className="md:hidden z-20 bg-background/80 backdrop-blur-md cursor-pointer shadow-md"
                aria-label="Open chat history"
              >
                <MessageSquare className="size-5 text-foreground" />
              </button>
              <div className="flex-none">
                <div className="size-10 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center">
                  <Bot className="size-4 text-primary" />
                </div>
              </div>
              <h1 className="text-lg font-bold text-foreground">Build Assistant</h1>
            </div>
          </div>
        </header>

        <div className="flex gap-0 flex-1 min-h-0 relative border border-white/[0.06] bg-white/[0.02] backdrop-blur-xl rounded-lg overflow-hidden">
          <div className="absolute top-0 left-0 -translate-x-1/2 -translate-y-1/2 w-[30%] aspect-square bg-gradient-to-tr from-primary/20 to-accent/10 rounded-full blur-[130px] pointer-events-none" />
          <div className="absolute bottom-0 right-0 translate-x-1/2 translate-y-1/2 w-[30%] aspect-square bg-gradient-to-bl from-accent/15 to-transparent rounded-full blur-[130px] pointer-events-none" />
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] bg-white/[0.02] rounded-full blur-[120px] pointer-events-none" />

          <div
            className={`hidden md:flex transition-all duration-300 ease-in-out flex-col shrink-0 ${
              isSidebarOpen
                ? "w-64 p-6 border-r border-white/[0.06] opacity-100"
                : "w-0 overflow-hidden opacity-0 border-r-0 p-0"
            }`}
          >
            <div className="flex flex-col gap-2 flex-1 overflow-y-auto no-scrollbar">
              <button
                onClick={handleNewChat}
                disabled={isCurrentChatEmpty}
                className="w-full bg-primary hover:bg-primary/90 text-background font-semibold rounded-xl h-10 mb-4 cursor-pointer flex gap-2 items-center justify-center text-sm disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Plus className="size-4" />
                <span>New Chat</span>
              </button>

              {sidebarChatsJSX}
            </div>
          </div>

          <div className="flex-1 relative">
            <div className="absolute inset-0 flex flex-col">
              <div className="hidden md:block absolute left-0 top-4 -translate-x-1/2 z-20">
                <button
                  type="button"
                  onClick={() => setIsSidebarOpen(!isSidebarOpen)}
                  className="flex items-center justify-center size-7 border border-white/[0.06] bg-background text-muted-foreground hover:text-foreground transition-colors cursor-pointer rounded-full shadow-md"
                  title={isSidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
                >
                  {isSidebarOpen ? (
                    <ChevronLeft className="size-4" />
                  ) : (
                    <ChevronRight className="size-4" />
                  )}
                </button>
              </div>

              <div
                className="flex-1 overflow-y-auto no-scrollbar px-3 py-3 sm:px-6 sm:py-6"
                ref={scrollRef}
              >
                {messageListJSX}
              </div>

              <div className="border-t border-white/[0.06] p-4 bg-white/[0.01] backdrop-blur-sm rounded-b-lg shrink-0">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSend();
                  }}
                  className="flex items-center gap-2"
                >
                  <textarea
                    ref={inputRef}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask about your build..."
                    disabled={isRunning}
                    rows={1}
                    className="flex-1 bg-white/[0.02] border border-white/[0.08] rounded-xl text-sm min-h-11 px-4 py-2.5 text-foreground placeholder:text-muted-foreground/50 outline-none focus:border-primary/40 focus:ring-1 focus:ring-primary/20 transition-colors resize-none leading-relaxed"
                  />
                  {isRunning ? (
                    <button
                      type="button"
                      onClick={handleStop}
                      className="shrink-0 size-11 flex items-center justify-center border border-white/[0.08] rounded-xl text-muted-foreground hover:text-foreground hover:bg-white/[0.02] transition-all cursor-pointer"
                    >
                      <Square className="size-4" />
                    </button>
                  ) : (
                    <button
                      type="submit"
                      disabled={!input.trim()}
                      className="shrink-0 size-11 flex items-center justify-center bg-primary hover:bg-primary/90 disabled:bg-muted disabled:cursor-not-allowed rounded-xl text-background transition-colors cursor-pointer"
                    >
                      <Send className="size-4" />
                    </button>
                  )}
                </form>
              </div>
            </div>
          </div>
        </div>
      </main>

      {confirmConfig?.isOpen && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm">
          <div className="bg-card border border-border rounded-xl p-6 max-w-sm w-full mx-4 shadow-2xl">
            <h3 className="text-base font-bold text-foreground mb-2">{confirmConfig.title}</h3>
            <p className="text-sm text-muted-foreground mb-6">{confirmConfig.message}</p>
            <div className="flex gap-2 justify-end">
              <button
                type="button"
                onClick={() => setConfirmConfig(null)}
                className="px-4 py-2 text-sm text-muted-foreground hover:text-foreground border border-border rounded-lg transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  confirmConfig.onConfirm();
                  setConfirmConfig(null);
                }}
                className="px-4 py-2 text-sm bg-destructive hover:bg-destructive/90 text-destructive-foreground rounded-lg transition-colors cursor-pointer"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
