import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Checkbox,
  FormControlLabel,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import LoadingButton from "@mui/lab/LoadingButton";

import { api } from "../api";
import { getLocalStorage, getIsSuperuser, Banners } from "../Utils";

function localToday() {
  const now = new Date();
  return [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");
}

export default function DailyCrewBriefingPage() {
  const group = getLocalStorage("group");
  const isChair = group === "chairperson" || getIsSuperuser();
  const [date, setDate] = useState(localToday);
  const [briefing, setBriefing] = useState(null);
  const [contribution, setContribution] = useState("");
  const [leadershipNotes, setLeadershipNotes] = useState("");
  const [finalBody, setFinalBody] = useState("");
  const [nextDayCheckinTime, setNextDayCheckinTime] = useState("");
  const [reportListEnabled, setReportListEnabled] = useState(false);
  const [reportListTime, setReportListTime] = useState("");
  const [reportListNotes, setReportListNotes] = useState("");
  const [includePossiblyKeep, setIncludePossiblyKeep] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api(`/api/daily-crew-briefing?date=${date}`);
      setBriefing(data);
      setLeadershipNotes(data.leadership_notes || "");
      setFinalBody(data.final_body || "");
      setNextDayCheckinTime(data.next_day_checkin_time || "");
      setReportListEnabled(Boolean(data.report_list_enabled));
      setReportListTime(data.report_list_time || "");
      setReportListNotes(data.report_list_notes || "");
      setIncludePossiblyKeep(Boolean(data.include_possibly_keep));
    } catch (err) {
      setError(err.message || "Could not load the daily briefing.");
    } finally {
      setLoading(false);
    }
  }, [date]);

  useEffect(() => {
    load();
  }, [load]);

  const perform = async (action, extra = {}, success = "") => {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await api("/api/daily-crew-briefing", {
        method: "POST",
        body: { date, action, ...extra },
      });
      if (result.briefing) {
        setBriefing(result.briefing);
        setLeadershipNotes(result.briefing.leadership_notes || "");
        setFinalBody(result.briefing.final_body || "");
        setNextDayCheckinTime(result.briefing.next_day_checkin_time || "");
        setReportListEnabled(Boolean(result.briefing.report_list_enabled));
        setReportListTime(result.briefing.report_list_time || "");
        setReportListNotes(result.briefing.report_list_notes || "");
        setIncludePossiblyKeep(Boolean(result.briefing.include_possibly_keep));
      } else if (result.id) {
        setBriefing(result);
        setLeadershipNotes(result.leadership_notes || "");
        setFinalBody(result.final_body || "");
        setNextDayCheckinTime(result.next_day_checkin_time || "");
        setReportListEnabled(Boolean(result.report_list_enabled));
        setReportListTime(result.report_list_time || "");
        setReportListNotes(result.report_list_notes || "");
        setIncludePossiblyKeep(Boolean(result.include_possibly_keep));
      } else {
        await load();
      }
      setNotice(success || "Saved.");
      return result;
    } catch (err) {
      setError(err.message || "The action could not be completed.");
      return null;
    } finally {
      setSaving(false);
    }
  };

  const addContribution = async () => {
    const text = contribution.trim();
    if (!text) return;
    const result = await perform("add_contribution", { content: text }, "Note added.");
    if (result) setContribution("");
  };

  const aiEnabled = Boolean(briefing?.ai_enabled);
  const isSent = briefing?.status === "sent";

  return (
    <Box className="page" sx={{ maxWidth: 1000, mx: "auto", p: { xs: 1, sm: 3 } }}>
      <Banners />
      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h5" gutterBottom>Nightly Notes</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Leadership notes and recurring crew-wide areas to work on. The nightly email goes to active, non-archived crew, including people who have already checked out.
        </Typography>
        <TextField
          label="Briefing date"
          type="date"
          size="small"
          value={date}
          onChange={(event) => setDate(event.target.value)}
          InputLabelProps={{ shrink: true }}
          sx={{ mb: 2, minWidth: 190 }}
        />
        {error ? <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert> : null}
        {notice ? <Alert severity="success" sx={{ mb: 2 }} onClose={() => setNotice("")}>{notice}</Alert> : null}
        {briefing ? (
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            <Alert severity={isSent ? "success" : briefing.status === "approved" ? "info" : "warning"} sx={{ py: 0 }}>
              Status: {briefing.status}
            </Alert>
            <Typography variant="body2" color="text.secondary">
              Email preview: {briefing.recipient_count} crew recipients
            </Typography>
          </Stack>
        ) : null}
      </Paper>

      <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
        <Typography variant="h6" gutterBottom>Notes from the day</Typography>
        {isChair ? (
          <>
            <TextField
              label="Central leadership notes"
              multiline
              minRows={4}
              fullWidth
              value={leadershipNotes}
              disabled={isSent}
              onChange={(event) => setLeadershipNotes(event.target.value)}
              helperText="Operational context and the key messages leadership wants included."
            />
            <LoadingButton
              loading={saving}
              disabled={isSent}
              variant="contained"
              sx={{ mt: 1 }}
              onClick={() => perform("save_notes", { leadership_notes: leadershipNotes }, "Leadership notes saved.")}
            >
              Save leadership notes
            </LoadingButton>
          </>
        ) : null}
        <Typography variant="subtitle1" sx={{ mt: 2 }}>Crew contributions</Typography>
        <Stack spacing={1} sx={{ mt: 1 }}>
          {(briefing?.contributions || []).map((item) => (
            <Box key={item.id} sx={{ border: 1, borderColor: "divider", borderRadius: 1, p: 1.5 }}>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={item.is_included}
                    disabled={isSent || saving}
                    onChange={(event) => perform("toggle_contribution", {
                      contribution_id: item.id,
                      is_included: event.target.checked,
                    }, "Contribution updated.")}
                  />
                }
                label={item.is_included ? "Include in AI context" : "Exclude from AI context"}
              />
              <Typography sx={{ whiteSpace: "pre-wrap" }}>{item.content}</Typography>
              <Typography variant="caption" color="text.secondary">
                Added {new Date(item.created_at).toLocaleString()}
              </Typography>
            </Box>
          ))}
          {!briefing?.contributions?.length ? (
            <Typography variant="body2" color="text.secondary">No crew contributions yet.</Typography>
          ) : null}
        </Stack>
        {!isSent ? (
          <Box sx={{ mt: 2 }}>
            <TextField
              label="Add a note from the day"
              multiline
              minRows={2}
              fullWidth
              value={contribution}
              onChange={(event) => setContribution(event.target.value)}
            />
            <LoadingButton
              loading={saving}
              disabled={!contribution.trim()}
              variant="outlined"
              sx={{ mt: 1 }}
              onClick={addContribution}
            >
              Add note from the day
            </LoadingButton>
          </Box>
        ) : null}
      </Paper>

      {isChair ? (
        <>
          <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
            <Typography variant="h6" gutterBottom>Next-day check-in and cuts report list</Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              These details are inserted into the email as factual information. The report list pulls volunteers marked Definitely Keep on the Cuts page; optionally include Possibly Keep. Names are sorted by last name and refreshed when the email is generated.
            </Typography>
            <Stack direction={{ xs: "column", sm: "row" }} spacing={2} sx={{ mb: 1 }}>
              <TextField label="Next-day check-in" type="time" size="small" value={nextDayCheckinTime} disabled={isSent} onChange={(event) => setNextDayCheckinTime(event.target.value)} InputLabelProps={{ shrink: true }} />
              <TextField label="Report-list time (optional)" type="time" size="small" value={reportListTime} disabled={isSent || !reportListEnabled} onChange={(event) => setReportListTime(event.target.value)} InputLabelProps={{ shrink: true }} />
            </Stack>
            <FormControlLabel control={<Checkbox checked={reportListEnabled} disabled={isSent} onChange={(event) => setReportListEnabled(event.target.checked)} />} label="Include Ball Crew Report List" />
            {reportListEnabled ? (
              <>
                <FormControlLabel control={<Checkbox checked={includePossiblyKeep} disabled={isSent} onChange={(event) => setIncludePossiblyKeep(event.target.checked)} />} label="Also include Possibly Keep" />
                <TextField label="Report-list notes (optional)" multiline minRows={2} fullWidth value={reportListNotes} disabled={isSent} onChange={(event) => setReportListNotes(event.target.value)} helperText="For example: Matches start at 12 instead of 11." sx={{ mt: 1 }} />
                <Typography variant="body2" sx={{ mt: 1, fontWeight: 600 }}>Current Cuts page report list ({briefing?.report_list_preview?.length || 0})</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: "pre-wrap" }}>
                  {(briefing?.report_list_preview || []).map((person) => person.first_name + " " + person.last_name).join("\n") || "No volunteers currently match the selected Keep status."}
                </Typography>
              </>
            ) : null}
            <LoadingButton loading={saving} disabled={isSent} variant="outlined" sx={{ mt: 1 }} onClick={() => perform("save_schedule", { next_day_checkin_time: nextDayCheckinTime, report_list_enabled: reportListEnabled, report_list_time: reportListTime, report_list_notes: reportListNotes, include_possibly_keep: includePossiblyKeep }, "Next-day reporting details saved.")}>
              Save next-day details
            </LoadingButton>
          </Paper>

          <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
            <Typography variant="h6" gutterBottom>Generate the nightly email</Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Uses leadership notes and included crew contributions as context, then adds recurring improvement themes from redacted written evaluation comments to the email draft. Evaluation comments are used for themes only—not copied into the email or linked to names, teams, IDs, or numeric scores. You can edit the draft before approval. Free-tier Gemini content may be used by Google to improve its products.
            </Typography>
            <FormControlLabel
              control={
                <Checkbox
                  checked={aiEnabled}
                  disabled={saving || isSent}
                  onChange={(event) => perform("set_ai_enabled", { enabled: event.target.checked }, "AI setting updated.")}
                />
              }
              label="Enable Gemini AI for this tournament"
            />
            <LoadingButton
              loading={saving}
              disabled={!aiEnabled || isSent}
              variant="contained"
              onClick={() => perform("generate_ai", {}, "Nightly email draft generated.")}
            >
              Generate Nightly Email
            </LoadingButton>
            {briefing?.improvement_themes ? (
              <Box sx={{ mt: 2 }}>
                <Typography variant="subtitle1">Areas to work on</Typography>
                <Typography sx={{ whiteSpace: "pre-wrap" }}>{briefing.improvement_themes}</Typography>
              </Box>
            ) : null}
          </Paper>

          <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
            <Typography variant="h6" gutterBottom>Email draft and approval</Typography>
            <TextField
              label="Final email body"
              multiline
              minRows={8}
              fullWidth
              value={finalBody}
              disabled={isSent}
              onChange={(event) => setFinalBody(event.target.value)}
            />
            <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ mt: 2 }}>
              <LoadingButton
                loading={saving}
                disabled={isSent}
                variant="outlined"
                onClick={() => perform("save_final", { final_body: finalBody }, "Email draft saved.")}
              >
                Save draft
              </LoadingButton>
              <LoadingButton
                loading={saving}
                disabled={isSent || !finalBody.trim()}
                variant="contained"
                onClick={() => perform("approve", {}, "Briefing approved.")}
              >
                Approve email
              </LoadingButton>
              <LoadingButton
                loading={saving}
                disabled={briefing?.status !== "approved" || isSent}
                color="success"
                variant="contained"
                onClick={() => {
                  if (window.confirm(`Send this approved briefing to ${briefing.recipient_count} active crew members?`)) {
                    perform("send", {}, "Email delivery run completed.");
                  }
                }}
              >
                Send approved email
              </LoadingButton>
            </Stack>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
              Sending is available only after chairperson approval. Failed recipient deliveries remain in the outbox and can be retried by sending again.
            </Typography>
          </Paper>

          {briefing?.deliveries?.length ? (
            <Paper sx={{ p: { xs: 2, sm: 3 }, mb: 2 }}>
              <Typography variant="h6" gutterBottom>Delivery history</Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                {Object.entries(briefing.delivery_counts || {}).map(([key, count]) => `${key}: ${count}`).join(" · ")}
              </Typography>
              <Stack spacing={0.5}>
                {briefing.deliveries.map((delivery) => (
                  <Typography key={delivery.email} variant="body2">
                    {delivery.email} — {delivery.status}{delivery.last_error ? ` · ${delivery.last_error}` : ""}
                  </Typography>
                ))}
              </Stack>
            </Paper>
          ) : null}
        </>
      ) : null}
      {loading ? <Typography color="text.secondary">Loading briefing…</Typography> : null}
    </Box>
  );
}
