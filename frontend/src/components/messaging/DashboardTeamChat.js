import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Alert,
  Avatar,
  Box,
  CircularProgress,
  IconButton,
  TextField,
  Typography,
} from "@mui/material";
import SendIcon from "@mui/icons-material/Send";
import GroupsOutlinedIcon from "@mui/icons-material/GroupsOutlined";
import { Link as RouterLink } from "react-router-dom";
import Button from "@mui/material/Button";
import { api } from "../api";
import "./dashboard-team-chat.css";

function formatTime(value) {
  if (!value) return "";
  const date = new Date(value);
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

export default function DashboardTeamChat() {
  const [status, setStatus] = useState(null);
  const [channels, setChannels] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const messagesRef = useRef([]);
  const bottomRef = useRef(null);
  const selectedIdRef = useRef("");

  const loadChannels = useCallback(async () => {
    const response = await api("/api/messaging/conversations");
    const data = Array.isArray(response) ? response : [];
    setChannels(data);
    setSelectedId((current) => {
      if (current && data.some((channel) => String(channel.id) === String(current))) return current;
      return data.length ? String(data[0].id) : "";
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    api("/api/messaging/status")
      .then((data) => {
        if (!cancelled) setStatus(data);
      })
      .catch((e) => !cancelled && setError(e.message || "Could not load team chat."))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!status?.available) return undefined;
    let cancelled = false;
    const refresh = () => loadChannels().catch((e) => {
      if (!cancelled) setError(e.message || "Could not refresh team chats.");
    });
    refresh();
    const timer = window.setInterval(refresh, 10000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [status, loadChannels]);

  useEffect(() => {
    selectedIdRef.current = selectedId;
    messagesRef.current = [];
    setMessages([]);
    if (!selectedId || !status?.available) return undefined;

    let cancelled = false;
    const load = async (initial = false) => {
      const latest = messagesRef.current[messagesRef.current.length - 1];
      const query = !initial && latest?.id ? `?after_id=${latest.id}` : "";
      try {
        const data = await api(`/api/messaging/conversations/${selectedId}/messages${query}`);
        if (cancelled || selectedIdRef.current !== selectedId) return;
        if (initial) {
          messagesRef.current = data;
          setMessages(data);
        } else if (data.length) {
          const known = new Set(messagesRef.current.map((message) => message.id));
          const merged = [...messagesRef.current, ...data.filter((message) => !known.has(message.id))];
          messagesRef.current = merged;
          setMessages(merged);
        }
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not load messages.");
      }
    };

    load(true);
    const timer = window.setInterval(() => load(false), 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [selectedId, status]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  const sendMessage = async (event) => {
    event.preventDefault();
    const body = draft.trim();
    if (!body || !selectedId || sending) return;
    setSending(true);
    setError("");
    try {
      const message = await api(`/api/messaging/conversations/${selectedId}/messages`, {
        method: "POST",
        body: { body },
      });
      if (selectedIdRef.current === selectedId) {
        const next = [...messagesRef.current, message];
        messagesRef.current = next;
        setMessages(next);
      }
      setDraft("");
      loadChannels().catch(() => {});
    } catch (e) {
      setError(e.message || "Your message could not be sent.");
    } finally {
      setSending(false);
    }
  };

  const selected = channels.find((channel) => String(channel.id) === String(selectedId));

  if (loading) {
    return <Box className="dashboard-chat-loading"><CircularProgress size={20} /></Box>;
  }

  if (!status?.available) {
    return (
      <Box className="dashboard-chat-unavailable">
        <Typography variant="body2" color="text.secondary">
          Team chats are available during the tournament dates configured in Tournament Settings.
        </Typography>
      </Box>
    );
  }

  return (
    <Box className="dashboard-chat">
      {error ? <Alert severity="error" onClose={() => setError("")} sx={{ mb: 1 }}>{error}</Alert> : null}
      {channels.length > 1 ? (
        <TextField
          select
          fullWidth
          size="small"
          label="Daily team chat"
          value={selectedId}
          onChange={(event) => setSelectedId(event.target.value)}
          SelectProps={{ native: true }}
          sx={{ mb: 1 }}
        >
          {channels.map((channel) => (
            <option key={channel.id} value={String(channel.id)}>
              {channel.title}
            </option>
          ))}
        </TextField>
      ) : null}

      {selected ? (
        <>
          <Box className="dashboard-chat-channel">
            <Avatar><GroupsOutlinedIcon /></Avatar>
            <Box minWidth={0} flex={1}>
              <Typography fontWeight={700} noWrap>{selected.title}</Typography>
              <Typography variant="caption" color="text.secondary">
                {selected.participants_count} assigned members
              </Typography>
            </Box>
          </Box>
          <Box className="dashboard-chat-messages" aria-live="polite">
            {messages.length ? messages.slice(-8).map((message) => {
              const mine = message.sender_id === status?.user_id;
              return (
                <Box key={message.id} className={`dashboard-chat-message${mine ? " mine" : ""}`}>
                  <Box className="dashboard-chat-bubble">
                    <Typography variant="caption" fontWeight={700} display="block">
                      {mine ? "You" : message.sender_name}
                    </Typography>
                    <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                      {message.body}
                    </Typography>
                    <Typography className="dashboard-chat-time">{formatTime(message.created_at)}</Typography>
                  </Box>
                </Box>
              );
            }) : (
              <Typography className="dashboard-chat-empty" variant="body2">
                No messages yet. Start the conversation with your team.
              </Typography>
            )}
            <div ref={bottomRef} />
          </Box>
          <Box component="form" className="dashboard-chat-compose" onSubmit={sendMessage}>
            <TextField
              fullWidth
              size="small"
              multiline
              maxRows={3}
              placeholder="Message your team…"
              value={draft}
              onChange={(event) => setDraft(event.target.value.slice(0, 4000))}
              inputProps={{ maxLength: 4000, "aria-label": "Message your team" }}
            />
            <IconButton type="submit" color="primary" disabled={!draft.trim() || sending} aria-label="Send team message">
              {sending ? <CircularProgress size={20} /> : <SendIcon />}
            </IconButton>
          </Box>
        </>
      ) : (
        <Box className="dashboard-chat-no-channel">
          <GroupsOutlinedIcon color="disabled" />
          <Typography variant="body2" color="text.secondary">
            You are not assigned to an active team chat yet.
          </Typography>
        </Box>
      )}
      <Box className="dashboard-chat-footer">
        <Typography variant="caption" color="text.secondary">
          Team-only chat. Please don't share personal contact information.
        </Typography>
        <Button component={RouterLink} to="/messages" size="small">Full chat</Button>
      </Box>
    </Box>
  );
}
