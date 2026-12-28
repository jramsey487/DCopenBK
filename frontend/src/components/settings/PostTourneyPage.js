import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  MenuItem,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import LoadingButton from "@mui/lab/LoadingButton";

import { api } from "../api";
import { Banners } from "../Utils";

export default function PostTourneyPage() {
  const [year, setYear] = useState("");
  const [data, setData] = useState(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (requestedYear = year) => {
    setLoading(true);
    setError("");
    try {
      const suffix = requestedYear ? `?year=${requestedYear}` : "";
      const result = await api(`/api/post-tourney${suffix}`);
      setData(result);
      setYear(String(result.year));
      setSubject(result.subject || "");
      setBody(result.body || "");
    } catch (err) {
      setError(err.message || "Could not load Post-Tourney.");
    } finally {
      setLoading(false);
    }
  }, [year]);

  useEffect(() => {
    load("");
  // Load the latest configured tournament once on mount.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const save = async () => {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await api("/api/post-tourney", {
        method: "POST",
        body: { year: Number(year), action: "save", subject, body },
      });
      setData(result);
      setSubject(result.subject);
      setBody(result.body);
      setNotice("Draft saved. No email has been sent.");
    } catch (err) {
      setError(err.message || "Could not save the draft.");
    } finally {
      setSaving(false);
    }
  };

  const send = async () => {
    if (!window.confirm(
      `Send the Post-Tourney thank-you email for ${year} to all ${data?.recipient_count || 0} eligible ballcrew members? This cannot be undone.`
    )) return;

    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await api("/api/post-tourney", {
        method: "POST",
        body: { year: Number(year), action: "save", subject, body },
      });
      setData(saved);
      const result = await api("/api/post-tourney", {
        method: "POST",
        body: { year: Number(year), action: "send", confirm_send: true },
      });
      setData(result);
      setNotice(`Thank-you email sent to ${result.sent_recipient_count} ballcrew members.`);
    } catch (err) {
      setError(err.message || "The email could not be sent.");
    } finally {
      setSaving(false);
    }
  };

  const isSent = Boolean(data?.is_sent);
  const years = data?.available_years || [];

  return (
    <Box className="page" sx={{ maxWidth: 1050, mx: "auto", p: { xs: 1, sm: 3 } }}>
      <Banners />
      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h5" gutterBottom>Post-Tourney</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Prepare the tournament thank-you email. Only ballcrew with at least one recorded check-in during the selected tournament year are included. Roster-only members are not recipients.
        </Typography>
        <TextField
          select
          size="small"
          label="Tournament year"
          value={year}
          onChange={(event) => {
            const nextYear = event.target.value;
            setYear(nextYear);
            load(nextYear);
          }}
          sx={{ minWidth: 180 }}
          disabled={loading || saving}
        >
          {years.map((item) => (
            <MenuItem key={item} value={String(item)}>{item}</MenuItem>
          ))}
        </TextField>
        {isSent ? (
          <Alert severity="success" sx={{ mt: 2 }}>
            Sent {data.sent_at ? new Date(data.sent_at).toLocaleString() : ""} to {data.sent_recipient_count} ballcrew members. This tournament's thank-you email is locked to prevent duplicate sends.
          </Alert>
        ) : null}
        {error ? <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert> : null}
        {notice ? <Alert severity="success" sx={{ mt: 2 }} onClose={() => setNotice("")}>{notice}</Alert> : null}
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h6" gutterBottom>Thank-you email</Typography>
        <TextField
          label="Email subject"
          fullWidth
          value={subject}
          disabled={isSent || loading}
          onChange={(event) => setSubject(event.target.value)}
          sx={{ mb: 2 }}
        />
        <TextField
          label="Email message"
          fullWidth
          multiline
          minRows={10}
          value={body}
          disabled={isSent || loading}
          onChange={(event) => setBody(event.target.value)}
          helperText="This message is sent as plain text and HTML. Line breaks are preserved."
        />
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ mt: 2 }}>
          <LoadingButton loading={saving} disabled={isSent || loading || !subject.trim() || !body.trim()} variant="outlined" onClick={save}>
            Save draft
          </LoadingButton>
          <LoadingButton loading={saving} disabled={isSent || loading || !subject.trim() || !body.trim() || !data?.recipient_count} variant="contained" color="success" onClick={send}>
            Confirm and send thank-you email
          </LoadingButton>
          <Button disabled={loading || saving} onClick={() => load(year)}>Refresh recipients</Button>
        </Stack>
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h6" gutterBottom>Email preview</Typography>
        <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>{subject || "No subject"}</Typography>
        <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", mt: 1 }}>{body || "Your email message will appear here."}</Typography>
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ sm: "center" }} spacing={1}>
          <Box>
            <Typography variant="h6">Recipient preview</Typography>
            <Typography variant="body2" color="text.secondary">
              Eligible ballcrew with a recorded check-in and an email address.
            </Typography>
          </Box>
          <Typography variant="h5" sx={{ fontWeight: 700 }}>{data?.recipient_count ?? "—"} recipients</Typography>
        </Stack>
        {loading ? (
          <Typography color="text.secondary" sx={{ mt: 2 }}>Loading recipients…</Typography>
        ) : (
          <Box sx={{ mt: 2, maxHeight: 420, overflow: "auto" }}>
            {(data?.recipients || []).map((person, index) => (
              <Box key={person.email} sx={{ display: "flex", justifyContent: "space-between", gap: 2, py: 0.75, borderBottom: 1, borderColor: "divider" }}>
                <Typography variant="body2">{index + 1}. {person.name}</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere", textAlign: "right" }}>{person.email}</Typography>
              </Box>
            ))}
            {!data?.recipients?.length ? (
              <Typography color="text.secondary">No eligible ballcrew with email addresses were found for this year.</Typography>
            ) : null}
          </Box>
        )}
      </Paper>
    </Box>
  );
}
