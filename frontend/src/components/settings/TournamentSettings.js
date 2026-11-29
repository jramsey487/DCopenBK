import React, { useState, useEffect, useRef } from "react";
import { Link as RouterLink } from "react-router-dom";

import Typography from "@mui/material/Typography";
import Tooltip from "@mui/material/Tooltip";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import TextField from "@mui/material/TextField";
import Autocomplete from "@mui/material/Autocomplete";
import Button from "@mui/material/Button";
import Switch from "@mui/material/Switch";
import FormControlLabel from "@mui/material/FormControlLabel";

import LoadingButton from "@mui/lab/LoadingButton/LoadingButton";

import Done from "@mui/icons-material/Done";
import Edit from "@mui/icons-material/Edit";
import Delete from "@mui/icons-material/Delete";
import Close from "@mui/icons-material/Close";
import AddCircle from "@mui/icons-material/AddCircle";

import {
  HelpIcon,
  HideShowToggle,
  getAuthHeader,
  Banners,
  getCurrentYear,
} from "../Utils";
import { localDateToIso, parseIsoDateLocal } from "../dateTime";
import { tournamentSettings } from "../HelpMessages";
import { api } from "../api";
import "./tournament-settings.css";
import ScheduleCalendar from "../schedule/ScheduleCalendar";

function DownloadButton({ setSuccessMsg, setErrorMsg }) {
  const [loading, setLoading] = useState(false);

  return (
    <LoadingButton
      loading={loading}
      variant="contained"
      size="small"
      onClick={() => {
        setLoading(true);
        fetch("/api/download", {
          method: "GET",
          headers: getAuthHeader(),
        })
          .then((response) => {
            if (response.ok) {
              setSuccessMsg("Downloaded all data!");
            } else {
              setErrorMsg("Error downloading data.");
            }
            return response.blob();
          })
          .then((blob) => {
            // Create blob link to download
            const url = window.URL.createObjectURL(new Blob([blob]));
            const link = document.createElement("a");
            link.href = url;
            link.setAttribute("download", `sample.zip`);
            // Append to html page, force download, and clean up by removing link
            document.body.appendChild(link);
            link.click();
            link.parentNode.removeChild(link);
            // downloadFile({
            //   data: data,
            //   fileName: "test.csv",
            //   fileType: "text/csv",
            // });
          })
          .then(() => setLoading(false));
      }}
    >
      Download
    </LoadingButton>
  );
}

function Banner({
  banner,
  bannerInput,
  audience,
  setSuccessMsg,
  setErrorMsg,
  setUpdated,
  newBanner = false,
}) {
  const [disabled, setDisabled] = useState(true);

  const defaultMessage = newBanner ? "" : banner.message;
  const [bannerMessage, setBannerMessage] = useState(defaultMessage);
  const [savedBanner, setSavedBanner] = useState(defaultMessage);

  const defaultBallkid = {
    id: banner?.ballkid,
    label: banner?.ballkid_name,
  };
  const [ballkid, setBallkid] = useState(newBanner ? null : defaultBallkid);
  const [savedBallkid, setSavedBallkid] = useState(
    newBanner ? null : defaultBallkid
  );
  const [ballkidsList, setBallkidsList] = useState([]);

  useEffect(() => {
    api("/api/list")
      .then((data) =>
        setBallkidsList(
          data.map((ballkid) => ({
            label: ballkid.first_name + " " + ballkid.last_name,
            id: ballkid.id,
          }))
        )
      )
      .catch((error) => window.alert(error.message));
  }, []);

  const chipClass =
    audience === "captains"
      ? "tournament-settings-banner-chip tournament-settings-banner-chip--captains"
      : audience === "ballkid"
      ? "tournament-settings-banner-chip tournament-settings-banner-chip--ballkid"
      : "tournament-settings-banner-chip";

  const audienceLabel =
    audience === "all"
      ? "Site-wide"
      : audience === "captains"
      ? "Captains"
      : "Ballkid";

  return disabled ? (
    newBanner ? (
      <button
        type="button"
        className="tournament-settings-add-banner"
        onClick={() => {
          setDisabled(false);
          setTimeout(() => bannerInput.current.focus(), 100);
        }}
      >
        <Tooltip title="Add Banner">
          <span className="tournament-settings-add-banner-inner">
            <AddCircle fontSize="small" />
            <span>Add banner</span>
          </span>
        </Tooltip>
      </button>
    ) : (
      <Box className="tournament-settings-banner-row">
        <div className="tournament-settings-banner-main">
          <div className="tournament-settings-banner-meta">
            <span className={chipClass}>{audienceLabel}</span>
            {audience === "ballkid" && banner?.ballkid_name ? (
              <span className="tournament-settings-banner-name">
                {banner.ballkid_name}
              </span>
            ) : null}
          </div>
          <p className="tournament-settings-banner-text">{banner.message}</p>
        </div>

        <div className="tournament-settings-banner-actions">
          <Tooltip title="Edit">
            <IconButton
              size="small"
              onClick={() => {
                setDisabled(false);
                setTimeout(() => bannerInput.current.focus(), 100);
              }}
            >
              <Edit />
            </IconButton>
          </Tooltip>

          <Tooltip title="Delete">
            <IconButton
              size="small"
              onClick={() =>
                fetch("/api/update-banner", {
                  method: "DELETE",
                  headers: getAuthHeader(),
                  body: JSON.stringify({
                    id: banner.id,
                  }),
                }).then((response) => {
                  if (response.ok) {
                    setUpdated(true);

                    setSuccessMsg(
                      "Banner deleted for all ballkids and captains! Refresh page to view updated banner(s)."
                    );
                  } else {
                    setErrorMsg("Error updating banner.");
                  }
                })
              }
            >
              <Delete />
            </IconButton>
          </Tooltip>
        </div>
      </Box>
    )
  ) : (
    <Box className="tournament-settings-banner-row is-editing">
      <div className="tournament-settings-banner-fields">
        <div className="tournament-settings-banner-meta">
          <span className={chipClass}>
            {newBanner ? `New · ${audienceLabel}` : `Edit · ${audienceLabel}`}
          </span>
        </div>
        <div className="tournament-settings-banner-fields-row">
          {audience === "ballkid" ? (
            <Autocomplete
              disablePortal
              openOnFocus
              options={ballkidsList}
              value={ballkid}
              onChange={(e, newVal) => {
                setBallkid(newVal);
              }}
              isOptionEqualToValue={(option, value) => option.id === value.id}
              renderInput={(params) => (
                <TextField
                  {...params}
                  variant="standard"
                  label="Ballkid"
                  required
                />
              )}
            />
          ) : null}

          <TextField
            variant="standard"
            value={bannerMessage}
            label="Banner message"
            disabled={disabled}
            inputRef={bannerInput}
            multiline
            onChange={(e) => setBannerMessage(e.target.value)}
          />
        </div>
      </div>

      <div className="tournament-settings-banner-actions">
        <IconButton
          size="small"
          color="primary"
          disabled={
            (banner.message === bannerMessage &&
              banner.ballkid_name === ballkid?.label) ||
            bannerMessage === ""
          }
          onClick={() =>
            fetch("/api/update-banner", {
              method: newBanner ? "POST" : "PATCH",
              headers: getAuthHeader(),
              body: JSON.stringify({
                id: newBanner ? 0 : banner.id,
                time: new Date().toLocaleString(),
                message: bannerMessage,
                audience: audience,
                ballkidId: ballkid?.id,
              }),
            }).then((response) => {
              if (response.ok) {
                setDisabled(true);
                setSavedBanner(bannerMessage);
                setSavedBallkid(ballkid);
                if (newBanner) {
                  setBannerMessage("");
                  setBallkid(null);
                }
                setUpdated(true);

                setSuccessMsg(
                  "Banner updated for all ballkids and captains! Refresh page to view updated banner(s)."
                );
              } else {
                setErrorMsg("Error updating banner.");
              }
            })
          }
        >
          <Tooltip title="Save">
            <Done />
          </Tooltip>
        </IconButton>

        <Tooltip title="Cancel">
          <IconButton
            size="small"
            onClick={() => {
              setDisabled(true);
              setBannerMessage(savedBanner);
              setBallkid(savedBallkid);
            }}
          >
            <Close />
          </IconButton>
        </Tooltip>
      </div>
    </Box>
  );
}

function BannerSection({ audience, setSuccessMsg, setErrorMsg }) {
  const [banners, setBanners] = useState([]);
  const [updated, setUpdated] = useState(false);

  const bannerInput = useRef(null);

  useEffect(() => {
    api("/api/banner-list")
      .then((data) =>
        setBanners(data.filter((banner) => banner.audience === audience))
      )
      .then(() => setUpdated(false))
      .catch((error) => setErrorMsg(error.message));
  }, [audience, updated]);

  return (
    <div className="tournament-settings-subsection">
      <h3 className="tournament-settings-subsection-title">
        {audience === "all"
          ? "Site-wide banners"
          : audience === "captains"
          ? "Captains-wide banners"
          : "Ballkid-specific banners"}
      </h3>

      <div className="tournament-settings-banner-list">
        {banners.map((banner, index) => (
          <Banner
            key={index}
            banner={banner}
            bannerInput={bannerInput}
            audience={audience}
            setSuccessMsg={setSuccessMsg}
            setErrorMsg={setErrorMsg}
            setUpdated={setUpdated}
          />
        ))}

        <Banner
          banner={{}}
          bannerInput={bannerInput}
          audience={audience}
          setSuccessMsg={setSuccessMsg}
          setErrorMsg={setErrorMsg}
          setUpdated={setUpdated}
          newBanner={true}
        />
      </div>
      {/* {disabled ? (
        ""
      ) : (
        <Button size="small" onClick={() => setDisabled(true)}>
          Cancel
        </Button>
      )} */}
    </div>
  );
}

export function BannerManagement({ setSuccessMsg, setErrorMsg }) {
  return (
    <Box>
      <Typography variant="h6" gutterBottom>
        Banners
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Banners stay visible in the app for people to reference and do not send
        a notification buzz. Use them for persistent tournament information.
      </Typography>
      <BannerSection
        audience="all"
        setSuccessMsg={setSuccessMsg}
        setErrorMsg={setErrorMsg}
      />
      <BannerSection
        audience="captains"
        setSuccessMsg={setSuccessMsg}
        setErrorMsg={setErrorMsg}
      />
      <BannerSection
        audience="ballkid"
        setSuccessMsg={setSuccessMsg}
        setErrorMsg={setErrorMsg}
      />
    </Box>
  );
}

function RemoveOutliers({ tournament, setSuccessMsg, setErrorMsg }) {
  const [param, setParam] = useState(tournament.rcal_ignore_outliers);
  const [disabled, setDisabled] = useState(true);

  return (
    <div className="tournament-settings-row-control">
      <TextField
        className="tournament-settings-param-input"
        variant="standard"
        size="small"
        value={param}
        style={{ width: 88 }}
        onChange={(e) => {
          setParam(e.target.value);
          setDisabled(false);
        }}
      />
      <IconButton
        color="primary"
        disabled={disabled}
        onClick={() => {
          setDisabled(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({
              rcal_ignore_outliers: param,
            }),
          }).then((response) => {
            if (response.ok) {
              setSuccessMsg(
                "Calibration ignore outliers parameter was updated!"
              );
            } else {
              setErrorMsg("Error updating ignore outliers parameter.");
            }
          });
        }}
      >
        <Tooltip title="Save">
          <Done />
        </Tooltip>
      </IconButton>
    </div>
  );
}

function YearThreshold({ tournament, setSuccessMsg, setErrorMsg }) {
  const [param, setParam] = useState(tournament.rcal_year_threshold);
  const [disabled, setDisabled] = useState(true);

  return (
    <div className="tournament-settings-row-control">
      <TextField
        className="tournament-settings-param-input"
        variant="standard"
        size="small"
        value={param}
        style={{ width: 88 }}
        onChange={(e) => {
          setParam(e.target.value);
          setDisabled(false);
        }}
      />
      <IconButton
        color="primary"
        disabled={disabled}
        onClick={() => {
          setDisabled(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({
              rcal_year_threshold: param,
            }),
          }).then((response) => {
            if (response.ok) {
              setSuccessMsg(
                "Calibration year threshold parameter was updated!"
              );
            } else {
              setErrorMsg(
                "Error updating calibration year threshold parameter."
              );
            }
          });
        }}
      >
        <Tooltip title="Save">
          <Done />
        </Tooltip>
      </IconButton>
    </div>
  );
}

function BucketSize({ tournament, setSuccessMsg, setErrorMsg }) {
  const [param, setParam] = useState(tournament.rcal_bucket_size);
  const [disabled, setDisabled] = useState(true);

  return (
    <div className="tournament-settings-row-control">
      <TextField
        className="tournament-settings-param-input"
        variant="standard"
        size="small"
        value={param}
        style={{ width: 88 }}
        onChange={(e) => {
          setParam(e.target.value);
          setDisabled(false);
        }}
      />
      <IconButton
        color="primary"
        disabled={disabled}
        onClick={() => {
          setDisabled(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({
              rcal_bucket_size: param,
            }),
          }).then((response) => {
            if (response.ok) {
              setSuccessMsg("Calibration bucket_size parameter was updated!");
            } else {
              setErrorMsg("Error updating calibration bucket_size parameter.");
            }
          });
        }}
      >
        <Tooltip title="Save">
          <Done />
        </Tooltip>
      </IconButton>
    </div>
  );
}

function CalibrationThreshold({ tournament, setSuccessMsg, setErrorMsg }) {
  const [param, setParam] = useState(tournament.rcal_calibration_threshold);
  const [disabled, setDisabled] = useState(true);

  return (
    <div className="tournament-settings-row-control">
      <TextField
        className="tournament-settings-param-input"
        variant="standard"
        size="small"
        value={param}
        style={{ width: 88 }}
        onChange={(e) => {
          setParam(e.target.value);
          setDisabled(false);
        }}
      />
      <IconButton
        color="primary"
        disabled={disabled}
        onClick={() => {
          setDisabled(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({
              rcal_calibration_threshold: param,
            }),
          }).then((response) => {
            if (response.ok) {
              setSuccessMsg(
                "Calibration distance to ideal threshold was updated!"
              );
            } else {
              setErrorMsg(
                "Error updating calibration distance to ideal threshold."
              );
            }
          });
        }}
      >
        <Tooltip title="Save">
          <Done />
        </Tooltip>
      </IconButton>
    </div>
  );
}

function todayStr() {
  const d = new Date();
  return `${String(d.getMonth() + 1).padStart(2, "0")}/${String(
    d.getDate()
  ).padStart(2, "0")}/${d.getFullYear()}`;
}

function dateToSlash(d) {
  if (!d) return null;
  return `${String(d.getMonth() + 1).padStart(2, "0")}/${String(
    d.getDate()
  ).padStart(2, "0")}/${d.getFullYear()}`;
}

function TournamentDateField({ label, value, onChange }) {
  const [open, setOpen] = useState(false);
  const display = value
    ? value.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : null;

  return (
    <div className="tournament-settings-date-field">
      <span className="tournament-settings-date-field-label">{label}</span>
      <button
        type="button"
        className="tournament-settings-date-field-btn"
        onClick={() => setOpen(true)}
      >
        <span
          className={
            display
              ? "tournament-settings-date-field-value"
              : "tournament-settings-date-field-placeholder"
          }
        >
          {display ?? "Select date"}
        </span>
        <span className="tournament-settings-date-field-icon" aria-hidden>
          <svg viewBox="0 0 24 24" fill="none" width="18" height="18">
            <rect
              x="3.5"
              y="5"
              width="17"
              height="16"
              rx="3"
              stroke="currentColor"
              strokeWidth="1.6"
            />
            <path
              d="M3.5 9.5H20.5"
              stroke="currentColor"
              strokeWidth="1.6"
            />
            <path
              d="M8 3V6.5M16 3V6.5"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
          </svg>
        </span>
      </button>

      {open ? (
        <ScheduleCalendar
          date={dateToSlash(value) ?? todayStr()}
          today={todayStr()}
          onSelect={(dateStr) => {
            const [mm, dd, yyyy] = dateStr.split("/");
            onChange(new Date(parseInt(yyyy, 10), parseInt(mm, 10) - 1, parseInt(dd, 10)));
          }}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </div>
  );
}

function TournamentDates({
  tournament,
  setUpdated,
  setSuccessMsg,
  setErrorMsg,
}) {
  const [start, setStart] = useState(() =>
    parseIsoDateLocal(tournament.start_date)
  );
  const [end, setEnd] = useState(() => parseIsoDateLocal(tournament.end_date));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setStart(parseIsoDateLocal(tournament.start_date));
    setEnd(parseIsoDateLocal(tournament.end_date));
  }, [tournament.start_date, tournament.end_date]);

  const dirty =
    localDateToIso(start) !== (tournament.start_date || "") ||
    localDateToIso(end) !== (tournament.end_date || "");

  return (
    <section className="tournament-settings-card">
      <h2 className="tournament-settings-section-title">Dates</h2>
      <div className="tournament-settings-date-row">
        <TournamentDateField
          label="Start Date"
          value={start}
          onChange={setStart}
        />
        <TournamentDateField label="End Date" value={end} onChange={setEnd} />
      </div>
      <Button
        color="primary"
        variant="contained"
        size="small"
        disabled={!dirty || saving}
        onClick={() => {
          if (start === null || end === null) {
            setErrorMsg("Start and end dates are required.");
            return;
          }
          if (start.getTime() >= end.getTime()) {
            setErrorMsg(
              "Tournament start date cannot be on or after the end date."
            );
            return;
          }
          setSaving(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({
              start_date: localDateToIso(start),
              end_date: localDateToIso(end),
            }),
          })
            .then((response) => {
              if (response.ok) {
                setSuccessMsg("Tournament dates updated.");
                setErrorMsg("");
                setUpdated(true);
              } else {
                return response.json().then((data) => {
                  throw new Error(
                    data.detail || "Error updating tournament dates."
                  );
                });
              }
            })
            .catch((err) => {
              setSuccessMsg("");
              setErrorMsg(err.message || "Error updating tournament dates.");
            })
            .finally(() => setSaving(false));
        }}
      >
        {saving ? "Saving…" : "Save dates"}
      </Button>
    </section>
  );
}

function BallcrewContactEmail({
  tournament,
  setUpdated,
  setSuccessMsg,
  setErrorMsg,
}) {
  const [email, setEmail] = useState(tournament.contact_email || "");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setEmail(tournament.contact_email || "");
  }, [tournament.contact_email]);

  const dirty = email.trim() !== (tournament.contact_email || "");

  return (
    <section className="tournament-settings-card">
      <h2 className="tournament-settings-section-title">Ballcrew contact</h2>
      <p className="tournament-settings-create-note">
        Public email address shown to applicants and ballcrew in contact and
        help links. Also used as the default recipient for operational alerts
        unless an alert-specific address is set. Leave blank to use the
        configured support mailbox.
      </p>
      <div className="tournament-settings-date-row">
        <TextField
          label="Ballcrew contact email"
          variant="standard"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          inputProps={{ maxLength: 254 }}
          sx={{ minWidth: 280, flex: 1 }}
        />
      </div>
      <Button
        color="primary"
        variant="contained"
        size="small"
        disabled={!dirty || saving}
        onClick={() => {
          setSaving(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({ contact_email: email.trim() }),
          })
            .then(async (response) => {
              if (!response.ok) {
                const data = await response.json();
                throw new Error(data.detail || "Error updating contact email.");
              }
              setSuccessMsg("Ballcrew contact email updated.");
              setErrorMsg("");
              setUpdated(true);
            })
            .catch((error) => {
              setSuccessMsg("");
              setErrorMsg(error.message || "Error updating contact email.");
            })
            .finally(() => setSaving(false));
        }}
      >
        {saving ? "Saving…" : "Save contact email"}
      </Button>
    </section>
  );
}

function OperationalAlertEmail({
  tournament,
  setUpdated,
  setSuccessMsg,
  setErrorMsg,
}) {
  const [email, setEmail] = useState(tournament.operational_alert_email || "");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setEmail(tournament.operational_alert_email || "");
  }, [tournament.operational_alert_email]);

  const dirty = email.trim() !== (tournament.operational_alert_email || "");

  return (
    <section className="tournament-settings-card">
      <h2 className="tournament-settings-section-title">Operational alerts</h2>
      <p className="tournament-settings-create-note">
        Email address for alerts when background notification or ticket-email
        delivery gets stuck or fails. Leave blank to use the public ballcrew contact email.
      </p>
      <div className="tournament-settings-date-row">
        <TextField
          label="Operational alert email"
          variant="standard"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          inputProps={{ maxLength: 254 }}
          sx={{ minWidth: 280, flex: 1 }}
        />
      </div>
      <Button
        color="primary"
        variant="contained"
        size="small"
        disabled={!dirty || saving}
        onClick={() => {
          setSaving(true);
          fetch("/api/get-tournament", {
            method: "PATCH",
            headers: getAuthHeader(),
            body: JSON.stringify({ operational_alert_email: email.trim() }),
          })
            .then(async (response) => {
              if (!response.ok) {
                const data = await response.json();
                throw new Error(data.detail || "Error updating alert email.");
              }
              setSuccessMsg("Operational alert email updated.");
              setErrorMsg("");
              setUpdated(true);
            })
            .catch((error) => {
              setSuccessMsg("");
              setErrorMsg(error.message || "Error updating alert email.");
            })
            .finally(() => setSaving(false));
        }}
      >
        {saving ? "Saving…" : "Save alert email"}
      </Button>
    </section>
  );
}

// Tryout dates and where each is held. These feed the public application
// form -- rookies pick a tryout to attend, veterans check the ones they can
// help at -- so setting them here (per season, alongside the tournament's
// own dates) is all it takes to update both forms for a new year.
const TRYOUT_SLOTS = [
  { n: 1, label: "First tryout" },
  { n: 2, label: "Second tryout" },
];

function TournamentTryouts({
  tournament,
  setUpdated,
  setSuccessMsg,
  setErrorMsg,
}) {
  const fromTournament = () => ({
    date1: parseIsoDateLocal(tournament.tryout_date_1),
    date2: parseIsoDateLocal(tournament.tryout_date_2),
    place1: tournament.tryout_location_1 || "",
    place2: tournament.tryout_location_2 || "",
  });
  const [values, setValues] = useState(fromTournament);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setValues(fromTournament());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    tournament.tryout_date_1,
    tournament.tryout_date_2,
    tournament.tryout_location_1,
    tournament.tryout_location_2,
  ]);

  const iso = (d) => (d ? localDateToIso(d) : "");
  const setValue = (key) => (value) =>
    setValues((v) => ({ ...v, [key]: value }));

  const dirty =
    iso(values.date1) !== (tournament.tryout_date_1 || "") ||
    iso(values.date2) !== (tournament.tryout_date_2 || "") ||
    values.place1.trim() !== (tournament.tryout_location_1 || "") ||
    values.place2.trim() !== (tournament.tryout_location_2 || "");

  const save = () => {
    setSaving(true);
    fetch("/api/get-tournament", {
      method: "PATCH",
      headers: getAuthHeader(),
      body: JSON.stringify({
        tryout_date_1: iso(values.date1) || null,
        tryout_date_2: iso(values.date2) || null,
        tryout_location_1: values.place1.trim(),
        tryout_location_2: values.place2.trim(),
      }),
    })
      .then((response) => {
        if (response.ok) {
          setSuccessMsg("Tryout dates and places updated.");
          setErrorMsg("");
          setUpdated(true);
        } else {
          return response.json().then((data) => {
            throw new Error(data.detail || "Error updating tryouts.");
          });
        }
      })
      .catch((err) => {
        setSuccessMsg("");
        setErrorMsg(err.message || "Error updating tryouts.");
      })
      .finally(() => setSaving(false));
  };

  return (
    <section className="tournament-settings-card">
      <h2 className="tournament-settings-section-title">Tryouts</h2>
      <p className="tournament-settings-create-note">
        Shown on the application form. Rookies pick one of these to attend;
        veterans can check the ones they can help out at.
      </p>
      {TRYOUT_SLOTS.map(({ n, label }) => (
        <div className="tournament-settings-date-row" key={n}>
          <TournamentDateField
            label={`${label} date`}
            value={values[`date${n}`]}
            onChange={setValue(`date${n}`)}
          />
          <TextField
            label={`${label} place`}
            variant="standard"
            value={values[`place${n}`]}
            onChange={(e) => setValue(`place${n}`)(e.target.value)}
            inputProps={{ maxLength: 200 }}
            sx={{ minWidth: 240, flex: 1 }}
          />
          {values[`date${n}`] ? (
            <Button size="small" onClick={() => setValue(`date${n}`)(null)}>
              Clear date
            </Button>
          ) : null}
        </div>
      ))}
      <Button
        color="primary"
        variant="contained"
        size="small"
        disabled={!dirty || saving}
        onClick={save}
      >
        {saving ? "Saving…" : "Save tryouts"}
      </Button>
    </section>
  );
}

function CreateTournament({ setUpdated, setSuccessMsg, setErrorMsg }) {
  const [year, setYear] = useState(getCurrentYear());
  const [start, setStart] = useState(null);
  const [end, setEnd] = useState(null);
  const [tryoutDate1, setTryoutDate1] = useState(null);
  const [tryoutDate2, setTryoutDate2] = useState(null);
  const [tryoutPlace1, setTryoutPlace1] = useState("");
  const [tryoutPlace2, setTryoutPlace2] = useState("");
  const [timezoneName] = useState(
    () => Intl.DateTimeFormat().resolvedOptions().timeZone || "America/New_York"
  );

  return (
    <div className="tournament-settings-create-grid">
      <p className="tournament-settings-create-note">
        No tournament currently exists for this year. Create one to configure
        dates and settings. Starting a new season? The{" "}
        <RouterLink to="/season-rollover">season checklist</RouterLink> walks
        through every step in order.
      </p>

      <div className="tournament-settings-create-fields">
        <div className="tournament-settings-year-field">
          <span className="tournament-settings-date-field-label">Year</span>
          <TextField
            className="tournament-settings-param-input"
            value={year}
            variant="standard"
            type="number"
            required
            onChange={(e) => setYear(parseInt(e.target.value, 10))}
          />
        </div>

        <div className="tournament-settings-date-row">
          <TournamentDateField
            label="Start Date"
            value={start}
            onChange={setStart}
          />
          <TournamentDateField label="End Date" value={end} onChange={setEnd} />
        </div>

        <p className="tournament-settings-create-note">
          Time zone: {timezoneName}. This is detected from the device creating the tournament and can be changed later.
        </p>
        <p className="tournament-settings-create-note">
          Tryouts (optional -- you can also set these later).
        </p>
        <div className="tournament-settings-date-row">
          <TournamentDateField
            label="First tryout date"
            value={tryoutDate1}
            onChange={setTryoutDate1}
          />
          <TextField
            label="First tryout place"
            variant="standard"
            value={tryoutPlace1}
            onChange={(e) => setTryoutPlace1(e.target.value)}
            inputProps={{ maxLength: 200 }}
            sx={{ minWidth: 240, flex: 1 }}
          />
        </div>
        <div className="tournament-settings-date-row">
          <TournamentDateField
            label="Second tryout date"
            value={tryoutDate2}
            onChange={setTryoutDate2}
          />
          <TextField
            label="Second tryout place"
            variant="standard"
            value={tryoutPlace2}
            onChange={(e) => setTryoutPlace2(e.target.value)}
            inputProps={{ maxLength: 200 }}
            sx={{ minWidth: 240, flex: 1 }}
          />
        </div>
      </div>

      <Button
        color="primary"
        variant="contained"
        onClick={() => {
          if (start === null || end === null) {
            setErrorMsg("Start and end dates are required.");
          } else if (start.getTime() >= end.getTime()) {
            setErrorMsg(
              "Tournament start date cannot be on or after the end date."
            );
          } else {
            fetch("/api/get-tournament", {
              method: "POST",
              headers: getAuthHeader(),
              body: JSON.stringify({
                year: year,
                timezone: timezoneName,
                start: localDateToIso(start),
                end: localDateToIso(end),
                // Optional; JSON.stringify drops the undefined ones.
                tryout_date_1: tryoutDate1 ? localDateToIso(tryoutDate1) : undefined,
                tryout_date_2: tryoutDate2 ? localDateToIso(tryoutDate2) : undefined,
                tryout_location_1: tryoutPlace1.trim() || undefined,
                tryout_location_2: tryoutPlace2.trim() || undefined,
              }),
            }).then((response) => {
              if (response.ok) {
                setSuccessMsg("Tournament created!");
                setErrorMsg("");
                setTimeout(() => setUpdated(true), 1000);
              } else {
                setSuccessMsg("");
                setErrorMsg("Error creating tournament.");
              }
              setYear("");
              setStart(null);
              setEnd(null);
              setTryoutDate1(null);
              setTryoutDate2(null);
              setTryoutPlace1("");
              setTryoutPlace2("");
            });
          }
        }}
      >
        Create Tournament
      </Button>
    </div>
  );
}

function TournamentTimezone({ tournament, setUpdated, setSuccessMsg, setErrorMsg }) {
  const [value, setValue] = useState(tournament.timezone || "America/New_York");
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    setValue(tournament.timezone || "America/New_York");
  }, [tournament.timezone]);

  const detected = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
  const dirty = value.trim() !== (tournament.timezone || "America/New_York");

  return (
    <section className="tournament-settings-card">
      <h2 className="tournament-settings-section-title">Time zone</h2>
      <p className="tournament-settings-create-note">
        Scheduling, shift reminders, and deadlines use this time zone. Your device's time zone only affects how times are displayed on your own device. Set this before creating shifts; it cannot be changed after the schedule exists.
        Detected on this device: {detected || "unavailable"}.
      </p>
      <div className="tournament-settings-date-row">
        <TextField
          label="IANA time zone"
          variant="standard"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="America/New_York"
          helperText="Example: America/New_York, Europe/London, or Asia/Tokyo"
          sx={{ minWidth: 260, flex: 1 }}
        />
        <Button
          size="small"
          disabled={!dirty || saving || !value.trim()}
          onClick={() => {
            setSaving(true);
            fetch("/api/get-tournament", {
              method: "PATCH",
              headers: getAuthHeader(),
              body: JSON.stringify({ timezone: value.trim() }),
            })
              .then(async (response) => {
                if (!response.ok) {
                  const data = await response.json();
                  throw new Error(data.detail || "Invalid time zone.");
                }
                setSuccessMsg("Tournament time zone updated.");
                setErrorMsg("");
                setUpdated(true);
              })
              .catch((error) => {
                setSuccessMsg("");
                setErrorMsg(error.message || "Error updating time zone.");
              })
              .finally(() => setSaving(false));
          }}
        >
          {saving ? "Saving…" : "Save time zone"}
        </Button>
      </div>
    </section>
  );
}

function DailyBriefingAISetting({ tournament, setUpdated, setSuccessMsg, setErrorMsg }) {
  const [enabled, setEnabled] = useState(Boolean(tournament.daily_briefing_ai_enabled));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setEnabled(Boolean(tournament.daily_briefing_ai_enabled));
  }, [tournament.daily_briefing_ai_enabled]);

  const save = async (value) => {
    setSaving(true);
    setErrorMsg("");
    try {
      await api("/api/get-tournament", {
        method: "PATCH",
        body: { daily_briefing_ai_enabled: value },
      });
      setEnabled(value);
      setSuccessMsg(value ? "Gemini AI enabled for daily crew briefings." : "Gemini AI disabled for daily crew briefings.");
      setUpdated(true);
    } catch (error) {
      setErrorMsg(error.message || "Could not update the AI briefing setting.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="tournament-settings-card">
      <h2 className="tournament-settings-section-title">Daily Crew Briefing</h2>
      <p className="tournament-settings-subtitle">
        Allow chairpeople to use Gemini to consolidate daily notes and anonymized written evaluation comments into recurring improvement themes. AI is optional; manual notes and email approval work without it.
      </p>
      <div className="tournament-settings-row">
        <span className="tournament-settings-row-label">
          Enable Gemini AI (free tier). Redacted comment text is sent to Google; free-tier content may be used to improve Google products. A chairperson must review and approve every email.
        </span>
        <FormControlLabel
          control={<Switch checked={enabled} disabled={saving} onChange={(event) => save(event.target.checked)} />}
          label={enabled ? "Enabled" : "Disabled"}
        />
      </div>
      <div className="tournament-settings-row">
        <span className="tournament-settings-row-label">
          Add notes, review the draft, and send the approved briefing.
        </span>
        <Button component={RouterLink} to="/daily-briefing" variant="contained" size="small">
          Open briefing
        </Button>
      </div>
    </section>
  );
}

export default function TournamentSettings(props) {
  const [tournament, setTournament] = useState();

  const [successMsg, setSuccessMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [updated, setUpdated] = useState(false);

  useEffect(() => {
    api("/api/get-tournament")
      .then((data) => setTournament(data))
      .then(() => setUpdated(false))
      .catch((error) => setErrorMsg(error.message));
  }, [updated]);

  return tournament === null || tournament === undefined ? (
    ""
  ) : (
    <div className="page tournament-settings-shell">
      <Banners />

      <div className="tournament-settings-page">
        <header className="tournament-settings-header">
          <div className="tournament-settings-title-row">
            <h1 className="tournament-settings-title">Tournament Settings</h1>
            <HelpIcon page="Tournament Settings" message={tournamentSettings} />
          </div>
          <p className="tournament-settings-subtitle">
            Manage banners, team visibility, rating calibration, and data
            exports.
          </p>
        </header>

        {successMsg ? (
          <div className="tournament-settings-alert success" role="status">
            {successMsg}
          </div>
        ) : null}
        {errorMsg ? (
          <div className="tournament-settings-alert error" role="alert">
            {errorMsg}
          </div>
        ) : null}

        {tournament.year === null ? (
          <section className="tournament-settings-card">
            <h2 className="tournament-settings-section-title">
              Create Tournament
            </h2>
            <CreateTournament
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />
          </section>
        ) : (
          <div className="tournament-settings-stack">
            <section className="tournament-settings-card">
              <h2 className="tournament-settings-section-title">
                Team Visibility
              </h2>
              {["", "finals "].map((teamType) => (
                <div className="tournament-settings-row" key={teamType}>
                  <span className="tournament-settings-row-label">
                    Visibility of {teamType}teams to captains and ballkids
                  </span>
                  <div className="tournament-settings-toggle">
                    <HideShowToggle
                      teamType={teamType.trim()}
                      defaultShow={
                        teamType === ""
                          ? tournament.show_teams
                          : tournament.show_finals_teams
                      }
                      setSuccessMsg={setSuccessMsg}
                      setErrorMsg={setErrorMsg}
                    />
                  </div>
                </div>
              ))}
            </section>

            <TournamentDates
              tournament={tournament}
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />

            <BallcrewContactEmail
              tournament={tournament}
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />

            <OperationalAlertEmail
              tournament={tournament}
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />

            <DailyBriefingAISetting
              tournament={tournament}
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />

            <TournamentTryouts
              tournament={tournament}
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />

            <TournamentTimezone
              tournament={tournament}
              setUpdated={setUpdated}
              setSuccessMsg={setSuccessMsg}
              setErrorMsg={setErrorMsg}
            />

            <section className="tournament-settings-card">
              <h2 className="tournament-settings-section-title">
                Calibration Settings
              </h2>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Distance-to-ideal threshold (exclude captains&apos; ratings)
                </span>
                <CalibrationThreshold
                  tournament={tournament}
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </div>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Ignore outliers parameter
                </span>
                <RemoveOutliers
                  tournament={tournament}
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </div>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Minimum year for calibration training (inclusive)
                </span>
                <YearThreshold
                  tournament={tournament}
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </div>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Bucket size (days)
                </span>
                <BucketSize
                  tournament={tournament}
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </div>
            </section>

            <section className="tournament-settings-card">
              <h2 className="tournament-settings-section-title">
                Season &amp; records
              </h2>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Export and download all data from the database
                </span>
                <DownloadButton
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </div>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Start a new season: guided checklist to back up, create the
                  tournament, archive the roster, clear test data and open
                  applications
                </span>
                <Button
                  component={RouterLink}
                  to="/season-rollover"
                  variant="contained"
                  size="small"
                >
                  Open checklist
                </Button>
              </div>
              <div className="tournament-settings-row">
                <span className="tournament-settings-row-label">
                  Audit log: who cut, moved, checked out or deleted what
                </span>
                <Button
                  component={RouterLink}
                  to="/action-log"
                  variant="contained"
                  size="small"
                >
                  View log
                </Button>
              </div>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
