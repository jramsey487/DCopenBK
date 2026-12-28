import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Chip,
  Divider,
  List,
  ListItemButton,
  ListItemText,
  Paper,
  Tab,
  Tabs,
  Typography,
} from "@mui/material";
import NotificationsNoneOutlinedIcon from "@mui/icons-material/NotificationsNoneOutlined";
import CampaignOutlinedIcon from "@mui/icons-material/CampaignOutlined";
import DirectMessagesPage from "../messaging/DirectMessagesPage";
import { api } from "../api";

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

export default function NotificationsPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState(0);
  const [feed, setFeed] = useState({ items: [], unread_count: 0 });
  const [error, setError] = useState("");

  const loadFeed = useCallback(() => {
    api("/api/notification-feed")
      .then((data) => { setFeed(data); setError(""); })
      .catch((err) => setError(err.message || "Could not load notifications."));
  }, []);

  useEffect(() => {
    loadFeed();
    const timer = window.setInterval(loadFeed, 30000);
    return () => window.clearInterval(timer);
  }, [loadFeed]);

  const markAllRead = () => {
    api("/api/notification-feed", { method: "PATCH", body: JSON.stringify({ all: true }) })
      .then(loadFeed)
      .catch((err) => setError(err.message || "Could not update notifications."));
  };

  const openItem = (item) => {
    if (!item.read) {
      api("/api/notification-feed", { method: "PATCH", body: JSON.stringify({ id: item.id }) })
        .finally(loadFeed);
    }
    navigate(item.target_url || "/");
  };

  return (
    <Paper sx={{ maxWidth: 820, mx: "auto", mt: { xs: 1, sm: 2 }, overflow: "hidden" }}>
      <Box sx={{ px: { xs: 2, sm: 3 }, pt: 2, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 2 }}>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
          <NotificationsNoneOutlinedIcon color="primary" />
          <Typography variant="h5" fontWeight={700}>Notifications &amp; Messages</Typography>
        </Box>
        {tab === 0 && feed.unread_count > 0 ? (
          <Button size="small" onClick={markAllRead}>Mark all as read</Button>
        ) : null}
      </Box>
      <Tabs value={tab} onChange={(_, value) => setTab(value)} sx={{ px: 2 }}>
        <Tab label={<Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>Notifications{feed.unread_count > 0 ? <Chip size="small" color="primary" label={feed.unread_count} /> : null}</Box>} />
        <Tab label="Messages" />
      </Tabs>
      <Divider />
      {tab === 0 ? (
        <Box>
          {error ? <Alert severity="error" sx={{ m: 2 }}>{error}</Alert> : null}
          {feed.items.length ? (
            <List disablePadding>
              {feed.items.map((item, index) => (
                <React.Fragment key={item.id}>
                  <ListItemButton onClick={() => openItem(item)} alignItems="flex-start" sx={{ px: { xs: 2, sm: 3 }, py: 2, bgcolor: item.read ? "transparent" : "action.hover" }}>
                    <Box sx={{ mr: 1.5, mt: 0.25, color: item.kind === "alert" ? "warning.main" : "primary.main" }}>
                      {item.kind === "banner" ? <CampaignOutlinedIcon /> : <NotificationsNoneOutlinedIcon />}
                    </Box>
                    <ListItemText
                      primary={<Box sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}><Typography component="span" fontWeight={item.read ? 500 : 700}>{item.title || (item.kind === "banner" ? "Announcement" : "Notification")}</Typography>{!item.read ? <Chip size="small" color="primary" label="New" /> : null}</Box>}
                      secondary={<><Typography component="span" variant="body2" color="text.primary" sx={{ display: "block", mt: 0.5 }}>{item.body}</Typography><Typography component="span" variant="caption" color="text.secondary" sx={{ display: "block", mt: 0.75 }}>{formatDate(item.created_at)}</Typography></>}
                    />
                  </ListItemButton>
                  {index < feed.items.length - 1 ? <Divider component="li" /> : null}
                </React.Fragment>
              ))}
            </List>
          ) : (
            <Box sx={{ py: 7, px: 3, textAlign: "center" }}>
              <NotificationsNoneOutlinedIcon sx={{ fontSize: 36, color: "text.disabled", mb: 1 }} />
              <Typography fontWeight={600}>You&apos;re all caught up</Typography>
              <Typography variant="body2" color="text.secondary">Announcements, banners, and alerts will appear here.</Typography>
            </Box>
          )}
        </Box>
      ) : <Box sx={{ p: { xs: 1, sm: 2 } }}><DirectMessagesPage /></Box>}
    </Paper>
  );
}
