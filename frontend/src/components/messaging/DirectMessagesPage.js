import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Alert,
  Avatar,
  Box,
  CircularProgress,
  Divider,
  IconButton,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import SendIcon from "@mui/icons-material/Send";
import GroupsOutlinedIcon from "@mui/icons-material/GroupsOutlined";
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

function formatChannelDate(value) {
  if (!value) return "";
  const date = new Date(`${value}T12:00:00`);
  return date.toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" });
}

export default function DirectMessagesPage() {
  const [status, setStatus] = useState(null);
  const [channels, setChannels] = useState([]);
  const [selected, setSelected] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const messagesRef = useRef([]);
  const bottomRef = useRef(null);
  const selectedId = selected?.id;

  const loadChannels = useCallback(async () => {
    const data = await api("/api/messaging/conversations");
    setChannels(data);
    return data;
  }, []);

  useEffect(() => {
    let cancelled = false;
    api("/api/messaging/status")
      .then((data) => {
        if (!cancelled) setStatus(data);
      })
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!status?.available) return undefined;
    let cancelled = false;
    const refresh = () => loadChannels().catch((e) => !cancelled && setError(e.message));
    refresh();
    const timer = window.setInterval(refresh, 10000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [status, loadChannels]);

  useEffect(() => {
    messagesRef.current = messages;
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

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
      const query = !initial && latest?.id ? `?after_id=${latest.id}` : "";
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
        loadChannels().catch(() => {});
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
  }, [selectedId, status, loadChannels]);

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
      loadChannels().catch(() => {});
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
        <Alert severity="info">Team chats are available during the tournament dates configured in Tournament Settings.</Alert>
      </Box>
    );
  }

  return (
    <Box className="dm-page">
      <Box className="dm-heading">
        <Box>
          <Typography variant="h5" fontWeight={700}>Team Chats</Typography>
          <Typography variant="body2" color="text.secondary">Daily conversations for your assigned teams</Typography>
        </Box>
      </Box>
      {error ? <Alert severity="error" onClose={() => setError("")} sx={{ mb: 1.5 }}>{error}</Alert> : null}
      <Alert severity="info" sx={{ mb: 1.5 }}>
        Chats are limited to assigned team members and chairpeople. Keep messages related to tournament operations; do not share personal contact information.
      </Alert>
      <Paper elevation={0} className={`dm-shell${selected ? " has-selection" : ""}`}>
        <Box className="dm-sidebar">
          <Box className="dm-sidebar-title">
            <Typography fontWeight={700}>Your daily teams</Typography>
            <Typography variant="caption" color="text.secondary">{channels.length}</Typography>
          </Box>
          <Box className="dm-conversation-list">
            {channels.map((channel) => (
              <button
                key={channel.id}
                type="button"
                className={`dm-conversation-option${selected?.id === channel.id ? " selected" : ""}`}
                onClick={() => { setSelected(channel); setError(""); }}
              >
                <Avatar><GroupsOutlinedIcon /></Avatar>
                <Box minWidth={0} flex={1}>
                  <Stack direction="row" alignItems="center" justifyContent="space-between" gap={1}>
                    <Typography fontWeight={600} noWrap>{channel.title}</Typography>
                    {channel.unread_count > 0 ? <span className="dm-unread">{channel.unread_count}</span> : null}
                  </Stack>
                  <Typography variant="caption" color="text.secondary" display="block">
                    {channel.participants_count} members · {formatChannelDate(channel.context_date)}
                  </Typography>
                  <Typography variant="body2" color="text.secondary" noWrap>
                    {channel.last_message || "No messages yet"}
                  </Typography>
                </Box>
              </button>
            ))}
            {channels.length === 0 ? (
              <Box className="dm-empty-list">
                <GroupsOutlinedIcon color="disabled" />
                <Typography variant="body2" color="text.secondary">You are not assigned to a team chat yet.</Typography>
              </Box>
            ) : null}
          </Box>
        </Box>
        <Divider orientation="vertical" flexItem />
        <Box className="dm-thread">
          {selected ? (
            <>
              <Box className="dm-thread-header">
                <IconButton className="dm-back-button" onClick={() => setSelected(null)} aria-label="Back to team chats"><ArrowBackIcon /></IconButton>
                <Avatar><GroupsOutlinedIcon /></Avatar>
                <Box minWidth={0}>
                  <Typography fontWeight={700} noWrap>{selected.title}</Typography>
                  <Typography variant="caption" color="text.secondary">
                    {selected.participants_count} assigned members · {formatChannelDate(selected.context_date)}
                  </Typography>
                </Box>
              </Box>
              <Divider />
              <Box className="dm-message-list">
                {messages.length === 0 ? (
                  <Box className="dm-thread-empty">
                    <Typography color="text.secondary" variant="body2">No messages in this team chat yet.</Typography>
                  </Box>
                ) : messages.map((message) => {
                  const mine = message.sender_id === status?.user_id;
                  return (
                    <Box key={message.id} className={`dm-message-row${mine ? " mine" : ""}`}>
                      <Box className="dm-message-bubble">
                        {!mine ? (
                          <Typography variant="caption" fontWeight={700} display="block" sx={{ mb: 0.4 }}>
                            {message.sender_name}{message.sender_role ? ` · ${message.sender_role}` : ""}
                          </Typography>
                        ) : null}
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
                  placeholder="Write to your team…"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value.slice(0, 4000))}
                  inputProps={{ maxLength: 4000 }}
                />
                <IconButton type="submit" color="primary" disabled={!draft.trim() || sending} aria-label="Send team message">
                  {sending ? <CircularProgress size={20} /> : <SendIcon />}
                </IconButton>
              </Box>
              <Typography className="dm-retention-note">This daily chat remains available through the end of the tournament. Messages are retained for one year.</Typography>
            </>
          ) : (
            <Box className="dm-thread-empty dm-welcome">
              <ChatBubbleOutlineIcon sx={{ fontSize: 42 }} color="disabled" />
              <Typography fontWeight={700}>Your team chats</Typography>
              <Typography variant="body2" color="text.secondary">Choose one of your assigned daily team chats.</Typography>
            </Box>
          )}
        </Box>
      </Paper>
    </Box>
  );
}
