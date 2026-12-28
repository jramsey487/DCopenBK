import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Alert,
  Avatar,
  Box,
  Button,
  CircularProgress,
  Divider,
  IconButton,
  InputAdornment,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import AddIcon from "@mui/icons-material/Add";
import SearchIcon from "@mui/icons-material/Search";
import SendIcon from "@mui/icons-material/Send";
import ChatBubbleOutlineIcon from "@mui/icons-material/ChatBubbleOutline";
import { api } from "../api";
import "./direct-messages.css";

function initials(name = "") {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

function formatMessageTime(value) {
  if (!value) return "";
  const date = new Date(value);
  return date.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export default function DirectMessagesPage() {
  const [status, setStatus] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [selected, setSelected] = useState(null);
  const [messages, setMessages] = useState([]);
  const [people, setPeople] = useState([]);
  const [search, setSearch] = useState("");
  const [composing, setComposing] = useState(false);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const messagesRef = useRef([]);
  const bottomRef = useRef(null);
  const selectedId = selected?.id;

  const loadConversations = useCallback(async () => {
    const data = await api("/api/messaging/conversations");
    setConversations(data);
    return data;
  }, []);

  useEffect(() => {
    let cancelled = false;
    api("/api/messaging/status")
      .then((data) => {
        if (!cancelled) setStatus(data);
        if (!data.available && !cancelled) {
          setError("Direct messaging is available only during the active tournament season.");
        }
      })
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!status?.available) return undefined;
    let cancelled = false;
    const refresh = () => loadConversations().catch((e) => !cancelled && setError(e.message));
    refresh();
    const timer = window.setInterval(refresh, 10000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [status, loadConversations]);

  useEffect(() => {
    messagesRef.current = messages;
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  useEffect(() => {
    if (!search.trim() || !composing) {
      setPeople([]);
      return undefined;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      api(`/api/messaging/people?q=${encodeURIComponent(search.trim())}`)
        .then((data) => !cancelled && setPeople(data))
        .catch((e) => !cancelled && setError(e.message));
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [search, composing]);

  useEffect(() => {
    if (!selectedId || !status?.available) {
      setMessages([]);
      messagesRef.current = [];
      return undefined;
    }
    let cancelled = false;
    messagesRef.current = [];
    setMessages([]);
    const load = async (initial = false) => {
      const latest = messagesRef.current[messagesRef.current.length - 1];
      const query = !initial && latest?.created_at
        ? `?after=${encodeURIComponent(latest.created_at)}`
        : "";
      try {
        const data = await api(`/api/messaging/conversations/${selectedId}/messages${query}`);
        if (cancelled) return;
        if (initial) {
          messagesRef.current = data;
          setMessages(data);
        } else if (data.length) {
          const known = new Set(messagesRef.current.map((message) => message.id));
          const merged = [...messagesRef.current, ...data.filter((message) => !known.has(message.id))];
          messagesRef.current = merged;
          setMessages(merged);
        }
        loadConversations().catch(() => {});
      } catch (e) {
        if (!cancelled) setError(e.message);
      }
    };
    load(true);
    const timer = window.setInterval(() => load(false), 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [selectedId, status, loadConversations]);

  const startConversation = async (person) => {
    try {
      const conversation = await api("/api/messaging/conversations", {
        method: "POST",
        body: { recipient_id: person.id },
      });
      await loadConversations();
      setSelected({ id: conversation.id, other_user: conversation.other_user });
      setComposing(false);
      setSearch("");
      setPeople([]);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };

  const sendMessage = async (event) => {
    event.preventDefault();
    const body = draft.trim();
    if (!body || !selected?.id || sending) return;
    setSending(true);
    try {
      const message = await api(`/api/messaging/conversations/${selected.id}/messages`, {
        method: "POST",
        body: { body },
      });
      messagesRef.current = [...messagesRef.current, message];
      setMessages(messagesRef.current);
      setDraft("");
      loadConversations().catch(() => {});
    } catch (e) {
      setError(e.message);
    } finally {
      setSending(false);
    }
  };

  if (loading) {
    return <Box className="dm-loading"><CircularProgress size={28} /></Box>;
  }

  if (!status?.available) {
    return (
      <Box className="dm-page">
        <Alert severity="info">Direct messaging is available during the tournament dates configured in Tournament Settings.</Alert>
      </Box>
    );
  }

  return (
    <Box className="dm-page">
      <Box className="dm-heading">
        <Box>
          <Typography variant="h5" fontWeight={700}>Messages</Typography>
          <Typography variant="body2" color="text.secondary">Private conversations with the ballcrew</Typography>
        </Box>
        <Button startIcon={<AddIcon />} variant="contained" onClick={() => { setComposing(true); setSelected(null); setSearch(""); }}>
          New message
        </Button>
      </Box>
      {error ? <Alert severity="error" onClose={() => setError("")} sx={{ mb: 1.5 }}>{error}</Alert> : null}
      <Paper elevation={0} className={`dm-shell${selected ? " has-selection" : ""}`}>
        <Box className="dm-sidebar">
          {composing ? (
            <Box className="dm-search-panel">
              <Stack direction="row" alignItems="center" justifyContent="space-between" mb={1.5}>
                <Typography fontWeight={700}>New message</Typography>
                <Button size="small" onClick={() => { setComposing(false); setSearch(""); }}>Cancel</Button>
              </Stack>
              <TextField
                autoFocus
                fullWidth
                size="small"
                placeholder="Find a ballcrew member"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> }}
              />
              <Box className="dm-conversation-list">
                {people.map((person) => (
                  <button key={person.id} type="button" className="dm-person-option" onClick={() => startConversation(person)}>
                    <Avatar>{initials(person.name)}</Avatar>
                    <Box minWidth={0} textAlign="left">
                      <Typography fontWeight={600} noWrap>{person.name}</Typography>
                      <Typography variant="caption" color="text.secondary">{person.role}</Typography>
                    </Box>
                  </button>
                ))}
                {search.trim() && people.length === 0 ? <Typography color="text.secondary" variant="body2" p={2}>No matching members.</Typography> : null}
              </Box>
            </Box>
          ) : (
            <>
              <Box className="dm-sidebar-title">
                <Typography fontWeight={700}>Conversations</Typography>
                <Typography variant="caption" color="text.secondary">{conversations.length}</Typography>
              </Box>
              <Box className="dm-conversation-list">
                {conversations.map((conversation) => (
                  <button
                    key={conversation.id}
                    type="button"
                    className={`dm-conversation-option${selected?.id === conversation.id ? " selected" : ""}`}
                    onClick={() => { setSelected(conversation); setError(""); }}
                  >
                    <Avatar>{initials(conversation.other_user.name)}</Avatar>
                    <Box minWidth={0} flex={1}>
                      <Stack direction="row" alignItems="center" justifyContent="space-between" gap={1}>
                        <Typography fontWeight={600} noWrap>{conversation.other_user.name}</Typography>
                        <Typography variant="caption" color="text.secondary" whiteSpace="nowrap">{formatMessageTime(conversation.last_message_at)}</Typography>
                      </Stack>
                      <Stack direction="row" alignItems="center" justifyContent="space-between" gap={1}>
                        <Typography variant="body2" color="text.secondary" noWrap>{conversation.last_message || "Start the conversation"}</Typography>
                        {conversation.unread_count > 0 ? <span className="dm-unread">{conversation.unread_count}</span> : null}
                      </Stack>
                    </Box>
                  </button>
                ))}
                {conversations.length === 0 ? (
                  <Box className="dm-empty-list">
                    <ChatBubbleOutlineIcon color="disabled" />
                    <Typography variant="body2" color="text.secondary">No conversations yet.</Typography>
                    <Button size="small" onClick={() => setComposing(true)}>Start a message</Button>
                  </Box>
                ) : null}
              </Box>
            </>
          )}
        </Box>
        <Divider orientation="vertical" flexItem />
        <Box className="dm-thread">
          {selected ? (
            <>
              <Box className="dm-thread-header">
                <IconButton className="dm-back-button" onClick={() => setSelected(null)} aria-label="Back to conversations"><ArrowBackIcon /></IconButton>
                <Avatar>{initials(selected.other_user.name)}</Avatar>
                <Box minWidth={0}>
                  <Typography fontWeight={700} noWrap>{selected.other_user.name}</Typography>
                  <Typography variant="caption" color="text.secondary">{selected.other_user.role}</Typography>
                </Box>
              </Box>
              <Divider />
              <Box className="dm-message-list">
                {messages.length === 0 ? (
                  <Box className="dm-thread-empty">
                    <Typography color="text.secondary" variant="body2">No messages yet. Say hello!</Typography>
                  </Box>
                ) : messages.map((message) => {
                  const mine = message.sender_id !== selected.other_user.id;
                  return (
                    <Box key={message.id} className={`dm-message-row${mine ? " mine" : ""}`}>
                      <Box className="dm-message-bubble">
                        <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{message.body}</Typography>
                        <Typography className="dm-message-time" component="div">{formatMessageTime(message.created_at)}</Typography>
                      </Box>
                    </Box>
                  );
                })}
                <div ref={bottomRef} />
              </Box>
              <Divider />
              <Box component="form" className="dm-compose" onSubmit={sendMessage}>
                <TextField
                  fullWidth
                  size="small"
                  multiline
                  maxRows={4}
                  placeholder="Write a message…"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value.slice(0, 4000))}
                  inputProps={{ maxLength: 4000 }}
                />
                <IconButton type="submit" color="primary" disabled={!draft.trim() || sending} aria-label="Send message">
                  {sending ? <CircularProgress size={20} /> : <SendIcon />}
                </IconButton>
              </Box>
              <Typography className="dm-retention-note">Messages are automatically deleted after one year.</Typography>
            </>
          ) : (
            <Box className="dm-thread-empty dm-welcome">
              <ChatBubbleOutlineIcon sx={{ fontSize: 42 }} color="disabled" />
              <Typography fontWeight={700}>Your messages</Typography>
              <Typography variant="body2" color="text.secondary">Choose a conversation or start a new message.</Typography>
            </Box>
          )}
        </Box>
      </Paper>
    </Box>
  );
}
