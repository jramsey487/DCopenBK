import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Divider,
  MenuItem,
  Paper,
  TextField,
  Typography,
} from "@mui/material";
import NotificationsActiveOutlined from "@mui/icons-material/NotificationsActiveOutlined";

import { ConfirmDialog, getAuthHeader } from "../Utils";
import { BannerManagement } from "./TournamentSettings";

const MAX_TITLE = 60;
const MAX_MESSAGE = 300;

export default function AnnouncementsPage() {
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [audience, setAudience] = useState("all");
  const [reach, setReach] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);

  const loadReach = useCallback(() => {
    fetch("/api/push-announcement", { headers: getAuthHeader() })
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then((data) => {
        setReach(data);
        setLoadError("");
      })
      .catch(() => setLoadError("Could not load who this alert would reach."));
  }, []);

  useEffect(() => {
    loadReach();
  }, [loadReach]);

  const count = reach ? reach[audience] : 0;
  const trimmed = message.trim();
  const canSend = Boolean(reach?.configured) && trimmed.length > 0 && count > 0;

  return (
    <Paper sx={{ p: 3, maxWidth: 720, mx: "auto", mt: 2 }}>
      <Typography variant="h5" gutterBottom>
        Banners &amp; Alerts
      </Typography>

      <BannerManagement
        setSuccessMsg={setNotice}
        setErrorMsg={setLoadError}
      />

      <Divider sx={{ my: 3 }} />

      <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 1 }}>
        <NotificationsActiveOutlined color="primary" />
        <Typography variant="h6">Alerts</Typography>
      </Box>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Publishing an alert immediately sends a push notification buzz to the
        selected audience of ballcrew with notifications enabled. Alerts cannot
        be unsent and do not remain visible in the app. Use a banner above for
        information people may need to find again.
      </Typography>

      {loadError ? (
        <Alert severity="error" sx={{ mb: 2 }}>
          {loadError}
        </Alert>
      ) : null}
      {reach && !reach.configured ? (
        <Alert severity="warning" sx={{ mb: 2 }}>
          Push notifications aren&apos;t configured on the server yet.
        </Alert>
      ) : null}
      {notice ? (
        <Alert severity="success" sx={{ mb: 2 }} onClose={() => setNotice("")}>
          {notice}
        </Alert>
      ) : null}

      <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <TextField
          select
          size="small"
          label="Send to"
          value={audience}
          onChange={(e) => setAudience(e.target.value)}
        >
          <MenuItem value="all">
            Everyone{reach ? ` (${reach.all} with notifications on)` : ""}
          </MenuItem>
          <MenuItem value="captains">
            Captains &amp; chairpeople
            {reach ? ` (${reach.captains} with notifications on)` : ""}
          </MenuItem>
        </TextField>

        <TextField
          size="small"
          label="Alert title (optional)"
          value={title}
          onChange={(e) => setTitle(e.target.value.slice(0, MAX_TITLE))}
          placeholder="DC Open Ballcrew"
          helperText={`${title.length}/${MAX_TITLE}`}
        />

        <TextField
          label="Alert message"
          multiline
          minRows={3}
          value={message}
          onChange={(e) => setMessage(e.target.value.slice(0, MAX_MESSAGE))}
          placeholder="e.g. Rain delay — stay near the ballcrew tent until further notice."
          helperText={`${message.length}/${MAX_MESSAGE}`}
        />

        <Button
          variant="contained"
          disabled={!canSend}
          onClick={() => setConfirmOpen(true)}
          sx={{ alignSelf: "flex-start" }}
        >
          Send alert
        </Button>
      </Box>

      <ConfirmDialog
        message={`This will immediately send a notification buzz with "${trimmed}" to ${count} ${count === 1 ? "person" : "people"}. It cannot be unsent.`}
        url="/api/push-announcement"
        body={{ title: title.trim(), message: trimmed, audience }}
        method="POST"
        open={confirmOpen}
        setOpen={setConfirmOpen}
        setUpdated={() => {
          setNotice(`Alert sent to ${count} ${count === 1 ? "person" : "people"}.`);
          setTitle("");
          setMessage("");
          loadReach();
        }}
      />
    </Paper>
  );
}
