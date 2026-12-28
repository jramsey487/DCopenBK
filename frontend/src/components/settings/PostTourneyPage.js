import React, { useCallback, useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import {
  Alert, Accordion, AccordionDetails, AccordionSummary, Box, Button,
  Checkbox, Chip, Divider, MenuItem, Paper, Stack, TextField, Typography,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import LoadingButton from "@mui/lab/LoadingButton";

import { api } from "../api";
import { Banners, getAuthHeader } from "../Utils";

const CATEGORY_LABELS = {
  communication: "Ballcrew communication",
  records: "Evaluations and records",
  archive: "Archive and export",
};

export default function PostTourneyPage() {
  const [year, setYear] = useState("");
  const [data, setData] = useState(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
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

  useEffect(() => { load(""); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const postAction = async (payload) => {
    const result = await api("/api/post-tourney", {
      method: "POST", body: { year: Number(year), ...payload },
    });
    setData(result);
    return result;
  };

  const save = async () => {
    setSaving(true); setError(""); setNotice("");
    try {
      await postAction({ action: "save", subject, body });
      setNotice("Thank-you email draft saved.");
    } catch (err) {
      setError(err.message || "Could not save the email.");
    } finally { setSaving(false); }
  };

  const sendThankYou = async () => {
    if (!window.confirm(`Send the ${year} thank-you email to all ${data?.recipient_count || 0} eligible ballcrew members? This cannot be undone.`)) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await postAction({ action: "save", subject, body });
      const result = await postAction({ action: "send", confirm_send: true });
      setNotice(`Thank-you email sent to ${result.sent_recipient_count} ballcrew members.`);
    } catch (err) {
      setError(err.message || "The email could not be sent.");
    } finally { setSaving(false); }
  };

  const updateChecklist = async (item, changes) => {
    setError("");
    try {
      const result = await postAction({ action: "checklist_update", item_id: item.id, ...changes });
      setData(result);
    } catch (err) { setError(err.message || "Could not update the checklist."); }
  };

  const addTask = async () => {
    const title = window.prompt("New Post-Tourney task");
    if (!title?.trim()) return;
    setSaving(true);
    try {
      await postAction({ action: "checklist_add", title: title.trim(), category: "records" });
    } catch (err) { setError(err.message || "Could not add the task."); }
    finally { setSaving(false); }
  };

  const sendCaptainFeedback = async () => {
    const ready = data?.captain_feedback?.ready || 0;
    if (!ready || !window.confirm(`Send final feedback rounds to ${ready} captain(s)? Each email will include only feedback that captain has not previously received.`)) return;
    setSaving(true); setError(""); setNotice("");
    try {
      const result = await api("/api/post-tourney", {
        method: "POST",
        body: { year: Number(year), action: "captain_feedback_send", confirm_send: true },
      });
      setNotice(`Queued final feedback emails for ${result.queued} captain(s). Refresh the page shortly to verify delivery.`);
      await load(year);
    } catch (err) { setError(err.message || "Could not queue captain feedback."); }
    finally { setSaving(false); }
  };

  const exportData = async () => {
    setExporting(true); setError(""); setNotice("");
    try {
      const response = await fetch("/api/download", { method: "GET", headers: getAuthHeader() });
      if (!response.ok) throw new Error("Could not export tournament records.");
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = "dcopenbk-data.zip";
      document.body.appendChild(link); link.click(); link.remove();
      window.URL.revokeObjectURL(url);
      setNotice("Tournament records exported.");
    } catch (err) { setError(err.message || "Could not export records."); }
    finally { setExporting(false); }
  };

  const isSent = Boolean(data?.is_sent);
  const years = data?.available_years || [];
  const checklist = data?.checklist || [];
  const completeCount = checklist.filter((item) => item.is_complete).length;
  const captainFeedback = data?.captain_feedback || { ready: 0, no_new_feedback: 0, no_email: 0, rows: [] };
  const rollup = data?.activity_rollup || { total_notable_events: 0, counts: {}, events: [] };

  return (
    <Box className="page" sx={{ maxWidth: 1100, mx: "auto", p: { xs: 1, sm: 3 } }}>
      <Banners />
      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h5" gutterBottom>Post-Tourney</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Year-specific closeout workspace for chairpeople.
        </Typography>
        <TextField select size="small" label="Tournament year" value={year}
          onChange={(event) => { setYear(event.target.value); load(event.target.value); }}
          sx={{ minWidth: 180 }} disabled={loading || saving}>
          {years.map((item) => <MenuItem key={item} value={String(item)}>{item}</MenuItem>)}
        </TextField>
        {error ? <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert> : null}
        {notice ? <Alert severity="success" sx={{ mt: 2 }} onClose={() => setNotice("")}>{notice}</Alert> : null}
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ sm: "center" }}>
          <Box>
            <Typography variant="h6">Closeout checklist</Typography>
            <Typography variant="body2" color="text.secondary">{completeCount} of {checklist.length} tasks complete</Typography>
          </Box>
          <Button onClick={addTask} disabled={loading || saving}>Add task</Button>
        </Stack>
        {Object.entries(CATEGORY_LABELS).map(([category, label]) => {
          const items = checklist.filter((item) => item.category === category);
          if (!items.length) return null;
          return <Box key={category} sx={{ mt: 2 }}>
            <Typography variant="subtitle1" fontWeight={700}>{label}</Typography>
            {items.map((item) => (
              <Box key={item.id} sx={{ py: 1, borderBottom: 1, borderColor: "divider" }}>
                <Stack direction="row" alignItems="center" spacing={1}>
                  <Checkbox checked={item.is_complete} onChange={(event) => updateChecklist(item, { is_complete: event.target.checked })} />
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Typography sx={{ textDecoration: item.is_complete ? "line-through" : "none" }}>{item.title}</Typography>
                    {item.description ? <Typography variant="caption" color="text.secondary">{item.description}</Typography> : null}
                  </Box>
                  {item.is_custom ? <Chip size="small" label="Custom" /> : null}
                </Stack>
                <TextField size="small" fullWidth multiline minRows={1} maxRows={4}
                  placeholder="Optional notes" value={item.notes || ""}
                  onBlur={(event) => { if (event.target.value !== (item.notes || "")) updateChecklist(item, { notes: event.target.value }); }}
                  onChange={(event) => setData((current) => ({ ...current, checklist: current.checklist.map((row) => row.id === item.id ? { ...row, notes: event.target.value } : row) }))}
                  sx={{ ml: 5, mt: 0.5, width: "calc(100% - 40px)" }} />
              </Box>
            ))}
          </Box>;
        })}
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ sm: "center" }} spacing={1}>
          <Box>
            <Typography variant="h6">Captain feedback</Typography>
            <Typography variant="body2" color="text.secondary">
              Final rounds include only feedback not already delivered to each captain. First-time recipients receive all available feedback, even below the three-submission threshold.
            </Typography>
          </Box>
          <LoadingButton loading={saving} variant="contained" onClick={sendCaptainFeedback} disabled={!captainFeedback.ready}>
            Send final feedback ({captainFeedback.ready})
          </LoadingButton>
        </Stack>
        <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ my: 2 }}>
          <Chip color="success" label={`${captainFeedback.ready} ready`} />
          <Chip label={`${captainFeedback.no_new_feedback} no new feedback`} />
          <Chip label={`${captainFeedback.no_email} no email`} />
        </Stack>
        {captainFeedback.rows.map((row) => (
          <Accordion key={row.captain} disableGutters>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Stack direction="row" alignItems="center" spacing={1} sx={{ width: "100%", pr: 1 }}>
                <Typography sx={{ flex: 1 }}>{row.name}</Typography>
                <Typography variant="body2" color="text.secondary">{row.new_feedback_count} new / {row.total_feedback_count} total</Typography>
                <Chip size="small" color={row.status === "ready" ? "success" : "default"} label={row.status === "ready" ? "Ready" : row.status === "no_email" ? "No email" : "No new feedback"} />
              </Stack>
            </AccordionSummary>
            <AccordionDetails>
              {row.preview_entries?.length ? row.preview_entries.map((entry, index) => (
                <Box key={index} sx={{ py: 1, borderBottom: 1, borderColor: "divider" }}>
                  {entry.rating_display ? <Typography variant="caption">Rating: {entry.rating_display}</Typography> : null}
                  {entry.context ? <Typography variant="caption" sx={{ ml: 1 }}>• {entry.context}</Typography> : null}
                  <Typography sx={{ whiteSpace: "pre-wrap" }}>{entry.comments}</Typography>
                  {entry.rater_name ? <Typography variant="caption" color="text.secondary">Name shared: {entry.rater_name}</Typography> : null}
                </Box>
              )) : <Typography variant="body2" color="text.secondary">No new feedback to preview.</Typography>}
            </AccordionDetails>
          </Accordion>
        ))}
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h6" gutterBottom>Thank-you email</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Only ballcrew with at least one recorded check-in during the selected tournament year are included.
        </Typography>
        {isSent ? <Alert severity="success" sx={{ mb: 2 }}>
          Sent {data.sent_at ? new Date(data.sent_at).toLocaleString() : ""} to {data.sent_recipient_count} ballcrew members.
        </Alert> : null}
        <TextField label="Email subject" fullWidth value={subject} disabled={isSent || loading}
          onChange={(event) => setSubject(event.target.value)} sx={{ mb: 2 }} />
        <TextField label="Email message" fullWidth multiline minRows={8} value={body}
          disabled={isSent || loading} onChange={(event) => setBody(event.target.value)} />
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ mt: 2 }}>
          <LoadingButton loading={saving} disabled={isSent || loading || !subject.trim() || !body.trim()} variant="outlined" onClick={save}>Save draft</LoadingButton>
          <LoadingButton loading={saving} disabled={isSent || loading || !subject.trim() || !body.trim() || !data?.recipient_count} variant="contained" color="success" onClick={sendThankYou}>Confirm and send thank-you email</LoadingButton>
          <Button disabled={loading || saving} onClick={() => load(year)}>Refresh</Button>
        </Stack>
        <Divider sx={{ my: 2 }} />
        <Typography variant="subtitle2">Recipient preview: {data?.recipient_count ?? "—"} eligible ballcrew members</Typography>
        <Box sx={{ mt: 1, maxHeight: 220, overflow: "auto" }}>
          {(data?.recipients || []).map((person) => <Typography key={person.email} variant="body2">{person.name} — {person.email}</Typography>)}
        </Box>
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ sm: "center" }}>
          <Box>
            <Typography variant="h6">Archive and export</Typography>
            <Typography variant="body2" color="text.secondary">Download the application's tournament data export when you need an offline archive (includes all years).</Typography>
          </Box>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}><Button component={RouterLink} to="/season-rollover" variant="outlined">Open archive tools</Button><LoadingButton loading={exporting} variant="contained" onClick={exportData}>Export all tournament data</LoadingButton></Stack>
        </Stack>
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h6" gutterBottom>Issues and activity rollup</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Automated summary of notable audit-log events from this calendar year. Use it as a starting point for the post-tournament group video meeting; it is not a definitive incident list.
        </Typography>
        <Typography variant="h4">{rollup.total_notable_events || 0}</Typography>
        <Typography variant="caption" color="text.secondary">Notable events logged</Typography>
        <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ my: 2 }}>
          {Object.entries(rollup.counts || {}).map(([key, count]) => <Chip key={key} label={`${key.replaceAll(".", " ")}: ${count}`} />)}
        </Stack>
        {rollup.events?.slice(0, 20).map((event, index) => (
          <Box key={index} sx={{ py: 0.75, borderBottom: 1, borderColor: "divider" }}>
            <Typography variant="body2">{event.action.replaceAll(".", " ")}{event.target_name ? ` — ${event.target_name}` : ""}</Typography>
            <Typography variant="caption" color="text.secondary">{new Date(event.created_at).toLocaleString()} {event.detail ? `• ${event.detail}` : ""}</Typography>
          </Box>
        ))}
        {!rollup.events?.length ? <Typography variant="body2" color="text.secondary">No notable audit events were found for this year.</Typography> : null}
      </Paper>
    </Box>
  );
}
