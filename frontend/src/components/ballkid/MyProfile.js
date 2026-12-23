import React, { useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import Button from "@mui/material/Button";
import Alert from "@mui/material/Alert";
import FormControl from "@mui/material/FormControl";
import InputLabel from "@mui/material/InputLabel";
import MenuItem from "@mui/material/MenuItem";
import Select from "@mui/material/Select";
import Shortcut from "@mui/icons-material/Shortcut";

import { getBallkidId } from "../Utils";
import {
  renderBallkidCutHistory,
  FinalsHistoryTable,
  AggregateMetrics,
} from "./BallkidPageChairperson";
import { CheckinHistoryChart } from "./CheckinHistoryChart";
import { api } from "../api";
import { CHECKOUT_OPTIONS } from "../Consts";
import { CaptainHistoryChart } from "./CaptainHistoryChart";
import MyWedThuAvailabilityCard from "./MyWedThuAvailabilityCard";
import {
  ProfilePageShell,
  ProfileLoadingState,
  ProfileErrorState,
  ProfileBrandedHero,
  ProfileTabs,
  ProfileContent,
  ProfilePanel,
  ProfileCard,
  ProfileInfoRow,
  ProfilePositionPills,
  ProfileCurrentTournamentCard,
  fetchTournament,
  shouldShowCurrentTournament,
  useProfileBackLink,
} from "./BallkidProfileLayout";

function SharedFeedbackSection() {
  const [feedback, setFeedback] = useState([]);
  useEffect(() => {
    api("/api/my-feedback").then(setFeedback).catch(() => setFeedback([]));
  }, []);
  if (!feedback.length) return null;
  return (
    <ProfileCard title="Feedback">
      <div className="ballkid-profile-card-body--padded">
        {feedback.map((item) => (
          <div key={item.id} className="my-shared-feedback-item">
            <div className="my-shared-feedback-date">
              {new Date(item.date + "T12:00:00").toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })}
            </div>
            <p>{item.comments}</p>
          </div>
        ))}
      </div>
    </ProfileCard>
  );
}

function RatingSection({ ballkid }) {
  const [params, setParams] = useState({});

  useEffect(() => {
    api(`/api/calibration-parameters/${ballkid.id}`)
      .then((data) => setParams(data))
      .catch((error) => window.alert(error.message));
  }, [ballkid.id]);

  if (!ballkid.is_captain) {
    return null;
  }

  return (
    <ProfileCard
      title="Ratings you've given"
      action={
        <RouterLink to="/my-ratings" className="ballkid-profile-card-action">
          View all →
        </RouterLink>
      }
    >
      <div className="ballkid-profile-card-body--padded">
        <Button
          size="small"
          variant="outlined"
          component={RouterLink}
          to="/my-ratings"
          endIcon={<Shortcut />}
          sx={{ mb: 2 }}
        >
          View all {params.num_rater_ratings} ratings by me
        </Button>
        <ProfileInfoRow
          label="Your avg given"
          value={Number(params.rater_raw_avg).toFixed(3)}
        />
        <ProfileInfoRow
          label="Std deviation"
          value={Number(params.rater_raw_stdev).toFixed(3)}
        />
      </div>
    </ProfileCard>
  );
}

const TABS = [
  { id: "info", label: "Info" },
  { id: "ratings", label: "Ratings" },
  { id: "analytics", label: "Analytics" },
  { id: "history", label: "Finals history" },
  { id: "cuts", label: "Previous cuts" },
];

export default function MyProfile(props) {
  const [ballkid, setBallkid] = useState(null);
  const [showTeams, setShowTeams] = useState(false);
  const [loadState, setLoadState] = useState("loading");
  const [cuts, setCuts] = useState([]);
  const [updated, setUpdated] = useState(false);
  const [checkoutTime, setCheckoutTime] = useState("");
  const [checkoutSaving, setCheckoutSaving] = useState(false);
  const [checkoutMessage, setCheckoutMessage] = useState("");
  const [checkoutMessageIsError, setCheckoutMessageIsError] = useState(false);
  const [tab, setTab] = useState("info");
  const { backTo, backLabel } = useProfileBackLink();

  const pk = getBallkidId();

  useEffect(() => {
    if (pk === null) {
      setLoadState("no_id");
      setBallkid(null);
      return;
    }

    setLoadState("loading");
    let cancelled = false;

    Promise.all([
      api("/api/get-ballkid/" + pk),
      api("/api/get-cut-history/" + pk).catch(() => []),
      fetchTournament(),
    ])
      .then(([ballkidData, cutsData, tournamentData]) => {
        if (cancelled) {
          return;
        }
        setBallkid(ballkidData);
        setCheckoutTime(ballkidData.checkout_comments ?? "");
        setCuts(cutsData);
        setShowTeams(Boolean(tournamentData.show_teams));
        setLoadState("ready");
        setUpdated(false);
      })
      .catch(() => {
        if (!cancelled) {
          setBallkid(null);
          setLoadState("error");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [updated, pk]);

  const saveCheckoutTime = async () => {
    setCheckoutSaving(true);
    setCheckoutMessage("");
    setCheckoutMessageIsError(false);
    try {
      const result = await api("/api/update-my-checkout-time", {
        method: "PATCH",
        body: { checkout_comments: checkoutTime },
      });
      setBallkid((current) =>
        current ? { ...current, checkout_comments: result.checkout_comments } : current
      );
      setCheckoutTime(result.checkout_comments ?? "");
      setCheckoutMessage("Planned checkout time saved.");
    } catch (error) {
      setCheckoutMessage(error.message || "Could not save planned checkout time.");
      setCheckoutMessageIsError(true);
    } finally {
      setCheckoutSaving(false);
    }
  };

  if (loadState === "no_id") {
    return (
      <ProfileErrorState>
        Your account is not linked to a ballkid record. Log out and back in
        after a chairperson links your user, or run{" "}
        <code>create_dev_user</code> for local dev.
      </ProfileErrorState>
    );
  }

  if (loadState === "loading") {
    return <ProfileLoadingState />;
  }

  if (loadState === "error" || ballkid == null) {
    return (
      <ProfileErrorState>
        Could not load your profile. Try refreshing or logging in again.
      </ProfileErrorState>
    );
  }

  const visibleTabs = (
    ballkid.is_active
      ? TABS
      : TABS.filter((t) => t.id === "info" || t.id === "cuts")
  ).filter((t) => t.id !== "ratings" || ballkid.is_captain);

  const activeTab = visibleTabs.some((t) => t.id === tab) ? tab : "info";

  return (
    <ProfilePageShell>
      <ProfileBrandedHero
        ballkid={ballkid}
        backTo={backTo}
        backLabel={backLabel}
      />

      <ProfileTabs
        tabs={visibleTabs}
        active={activeTab}
        onChange={setTab}
      />

      <ProfileContent>
        <ProfilePanel id="info" active={activeTab}>
          <ProfileCard title="Personal info">
            <ProfileInfoRow label="Age" value={ballkid.age} />
            <ProfileInfoRow
              label="Experience"
              value={`${ballkid.num_years_experience} years`}
            />
            <ProfileInfoRow label="Phone" value={ballkid.phone} />
            <ProfileInfoRow
              label="Emergency contact"
              value={ballkid.emergency_name}
            />
            <ProfileInfoRow
              label="Emergency phone"
              value={ballkid.emergency_phone}
            />
            <ProfileInfoRow label="Preferred position">
              <ProfilePositionPills value={ballkid.preferred_position} />
            </ProfileInfoRow>
          </ProfileCard>

          <SharedFeedbackSection />\n          {ballkid.is_active ? <MyWedThuAvailabilityCard /> : null}

          {ballkid.is_checked_in ? (
            <ProfileCard title="Planned checkout time">
              <div className="ballkid-profile-card-body--padded">
                <p>
                  Choose when you currently plan to leave. This is only a
                  planning preference; saving it does not check you out.
                </p>
                <FormControl fullWidth size="small" sx={{ mb: 2 }}>
                  <InputLabel id="my-checkout-time-label">
                    Planned checkout time
                  </InputLabel>
                  <Select
                    labelId="my-checkout-time-label"
                    id="my-checkout-time"
                    label="Planned checkout time"
                    value={checkoutTime}
                    onChange={(event) => {
                      setCheckoutTime(event.target.value);
                      setCheckoutMessage("");
                    }}
                  >
                    <MenuItem value="">
                      <em>No preference</em>
                    </MenuItem>
                    {CHECKOUT_OPTIONS.map((option) => (
                      <MenuItem key={option} value={option}>
                        {option}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
                <Button
                  variant="contained"
                  onClick={saveCheckoutTime}
                  disabled={
                    checkoutSaving ||
                    checkoutTime === (ballkid.checkout_comments ?? "")
                  }
                >
                  {checkoutSaving ? "Saving…" : "Save checkout time"}
                </Button>
                {checkoutMessage ? (
                  <Alert
                    severity={checkoutMessageIsError ? "error" : "success"}
                    sx={{ mt: 2 }}
                  >
                    {checkoutMessage}
                  </Alert>
                ) : null}
              </div>
            </ProfileCard>
          ) : null}

          {shouldShowCurrentTournament(ballkid, showTeams) ? (
            <ProfileCurrentTournamentCard ballkid={ballkid} />
          ) : null}
        </ProfilePanel>

        {ballkid.is_active ? (
          <>
            {ballkid.is_captain ? (
              <ProfilePanel id="ratings" active={activeTab}>
                <RatingSection ballkid={ballkid} />
              </ProfilePanel>
            ) : null}

            <ProfilePanel id="analytics" active={activeTab}>
              <ProfileCard title="Season stats">
                <div className="ballkid-profile-card-body--padded ballkid-profile-season-stats">
                  <AggregateMetrics pk={pk} />
                </div>
              </ProfileCard>
              <ProfileCard title="Check-in history">
                <div className="ballkid-profile-chart-wrap">
                  <CheckinHistoryChart pk={pk} />
                </div>
              </ProfileCard>
              <ProfileCard title="Time under each captain">
                <div className="ballkid-profile-chart-wrap">
                  <CaptainHistoryChart pk={pk} />
                </div>
              </ProfileCard>
            </ProfilePanel>

            <ProfilePanel id="history" active={activeTab}>
              <ProfileCard title="Finals history" padded>
                <FinalsHistoryTable pk={pk} />
              </ProfileCard>
            </ProfilePanel>
          </>
        ) : null}

        <ProfilePanel id="cuts" active={activeTab}>
          <ProfileCard title="Previous years' cuts">
            {cuts?.length ? (
              renderBallkidCutHistory(cuts)
            ) : (
              <div className="ballkid-profile-empty">
                No cut history to show.
              </div>
            )}
          </ProfileCard>
        </ProfilePanel>
      </ProfileContent>
    </ProfilePageShell>
  );
}
