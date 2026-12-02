import React, { useEffect, useRef, useState } from "react";
import { useParams, Link as RouterLink, useLocation } from "react-router-dom";

import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid";
import Button from "@mui/material/Button";
import Box from "@mui/material/Box";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import IconButton from "@mui/material/IconButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import ListItemText from "@mui/material/ListItemText";
import TextField from "@mui/material/TextField";
import Alert from "@mui/material/Alert";
import Table from "@mui/material/Table";
import TableContainer from "@mui/material/TableContainer";
import TableRow from "@mui/material/TableRow";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableHead from "@mui/material/TableHead";
import CircularProgress from "@mui/material/CircularProgress";
import Tooltip from "@mui/material/Tooltip";
import Rating from "@mui/material/Rating";
import Add from "@mui/icons-material/Add";

import LoadingButton from "@mui/lab/LoadingButton/LoadingButton";

import MoreVert from "@mui/icons-material/MoreVert";
import Dangerous from "@mui/icons-material/Dangerous";
import PriorityHigh from "@mui/icons-material/PriorityHigh";
import ArrowCircleUp from "@mui/icons-material/ArrowCircleUp";
import ArrowCircleDown from "@mui/icons-material/ArrowCircleDown";
import Archive from "@mui/icons-material/Archive";
import Unarchive from "@mui/icons-material/Unarchive";
import ReportOff from "@mui/icons-material/ReportOff";
import Shortcut from "@mui/icons-material/Shortcut";
import RemoveCircle from "@mui/icons-material/RemoveCircle";
import AddCircle from "@mui/icons-material/AddCircle";
import Done from "@mui/icons-material/Done";
import Close from "@mui/icons-material/Close";
import Edit from "@mui/icons-material/Edit";

import CaptainFeedbackSection from "../ratings/CaptainFeedbackSection";
import { api } from "../api";
import { CheckinHistoryChart } from "./CheckinHistoryChart";
import { CaptainHistoryChart } from "./CaptainHistoryChart";
import { CourtHistoryChart } from "./CourtHistoryChart";
import { RaterParamsChart } from "./RaterParamsChart";
import { BallkidParamsChart } from "./BallkidParamsChart";

import {
  getBallkidId,
  getIsSuperuser,
  getLocalStorage,
  useIsMobile,
  getTimeFloat,
  getDurationStr,
  Alerts,
  RatingButton,
  DraftRatingButton,
  toPercent,
  getTimeStr,
  getCurrentYear,
} from "../Utils";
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
  isBallkidCut,
  useProfileBackLink,
} from "./BallkidProfileLayout";
import {
  NUM_RATERS_WARNING_THRESHOLD,
  NUM_RATINGS_WARNING_THRESHOLD,
  MARGINS,
  CHART_COLORS,
  CHECKOUT_OPTIONS,
  LAST_DAY_OPTIONS,
} from "../Consts";

function updateBallkid(ballkid, fields) {
  return api("/api/update-ballkid", {
    method: "PATCH",
    body: { ballkid_id: ballkid.id, ...fields },
    invalidates: ["/api/list", "/api/sorted-list"],
  });
}

const CHAIR_TABS = [
  { id: "info", label: "Info" },
  { id: "ratings", label: "Ratings" },
  { id: "analytics", label: "Analytics" },
  { id: "history", label: "Finals history" },
  { id: "cuts", label: "Previous cuts" },
];

function profileHeaderStatus(ballkid) {
  if (ballkid.is_banned) {
    return (
      <span className="ballkid-profile-status ballkid-profile-status--cut">
        Banned
      </span>
    );
  }
  if (ballkid.is_cut) {
    return (
      <span className="ballkid-profile-status ballkid-profile-status--cut">
        Cut
      </span>
    );
  }
  if (!ballkid.is_active) {
    return (
      <span className="ballkid-profile-status ballkid-profile-status--inactive">
        Inactive
      </span>
    );
  }
}

function profileHeaderActions(
  ballkid,
  setUpdated,
  setErrorMsg,
  setSuccessMsg
) {
  if (ballkid.is_banned || ballkid.is_cut || !ballkid.is_active) {
    return null;
  }
  return (
    <ChairpersonHeroMobileActions
      ballkid={ballkid}
      setUpdated={setUpdated}
      setErrorMsg={setErrorMsg}
      setSuccessMsg={setSuccessMsg}
    />
  );
}

function profileOverflowMenu(ballkid, setUpdated) {
  const isCut = isBallkidCut(ballkid);
  const isActive = ballkid.is_active === true || ballkid.is_active === "true";

  return ballkid.is_banned || isCut || !isActive ? (
    <InactiveOverflowMenu ballkid={ballkid} setUpdated={setUpdated} />
  ) : (
    <ActiveOverflowMenu ballkid={ballkid} setUpdated={setUpdated} />
  );
}

function useCheckinToggle(ballkid, setUpdated, setErrorMsg, setSuccessMsg) {
  const [loading, setLoading] = useState(false);
  const checkedIn = ballkid.is_checked_in;

  const toggleCheckin = () => {
    setLoading(true);
    setErrorMsg("");
    updateBallkid(ballkid, { is_checked_in: !checkedIn, })
      .then(() => {
        setSuccessMsg(
          checkedIn ? "Checked out successfully." : "Checked in successfully."
        );
        setUpdated(true);
      })
      .catch(() => {
        setErrorMsg(
          "Could not update check-in. For local dev, run: python manage.py create_dev_user"
        );
      })
      .finally(() => setLoading(false));
  };

  return { loading, checkedIn, toggleCheckin };
}

function CheckinToggleButton({ loading, checkedIn, toggleCheckin, fullWidth }) {
  return (
    <LoadingButton
      type="button"
      size={fullWidth ? "medium" : "small"}
      fullWidth={fullWidth}
      className={`ballkid-profile-checkin-btn${
        checkedIn
          ? " ballkid-profile-checkin-btn--out"
          : " ballkid-profile-checkin-btn--in"
      }`}
      variant="contained"
      loading={loading}
      color={checkedIn ? "error" : "success"}
      onClick={toggleCheckin}
    >
      {checkedIn ? "Check out" : "Check in"}
    </LoadingButton>
  );
}

function ChairpersonHeroMobileActions({
  ballkid,
  setUpdated,
  setErrorMsg,
  setSuccessMsg,
}) {
  const isMobile = useIsMobile();
  const { loading, checkedIn, toggleCheckin } = useCheckinToggle(
    ballkid,
    setUpdated,
    setErrorMsg,
    setSuccessMsg
  );
  const myId = getBallkidId();
  const isOwnProfile = myId != null && Number(ballkid.id) === myId;

  return (
    <div className="ballkid-profile-hero-mobile-actions">
      <CheckinToggleButton
        loading={loading}
        checkedIn={checkedIn}
        toggleCheckin={toggleCheckin}
        fullWidth={isMobile}
      />
      {ballkid.have_draft && !isOwnProfile ? (
        <DraftRatingButton ballkid={ballkid} setUpdated={setUpdated} />
      ) : (
        <RatingButton
          ballkid={ballkid}
          setUpdated={setUpdated}
          isMobile={isMobile}
        />
      )}
    </div>
  );
}

function renderPreferredPosition(ballkid, setBallkid) {
  const ALL_POSITIONS = ["Back", "Net", "Back/Net", "Net/Back"];

  return (
    <Box
      sx={{
        display: "flex",
        flexWrap: "nowrap",
        gap: { xs: 0.5, sm: 1 },
        alignItems: "center",
        pt: 0.25,
        width: "100%",
      }}
    >
      {ALL_POSITIONS.map((pos) => {
        const isSelected = ballkid.preferred_position === pos;
        return (
          <Button
            key={pos}
            size="small"
            variant={isSelected ? "contained" : "outlined"}
            color={isSelected ? "primary" : "inherit"}
            disableElevation
            sx={{
              borderRadius: "16px",
              textTransform: "none",
              px: { xs: 1, sm: 1.5 },
              py: 0.25,
              minWidth: 0,
              flex: { xs: "1 1 0", sm: "0 0 auto" },
              fontSize: { xs: "0.75rem", sm: "0.8125rem" },
              fontWeight: isSelected ? 600 : 400,
              opacity: isSelected ? 1 : 0.7,
              boxShadow: "none",
              whiteSpace: "nowrap",
              "&:hover": { opacity: 1 },
              ...(isSelected
                ? {
                    backgroundColor: "var(--bp-nav)",
                    color: "#fff",
                    "&:hover": { backgroundColor: "var(--bp-nav)" },
                  }
                : {
                    borderColor: "var(--bp-border)",
                    color: "inherit",
                  }),
            }}
            onClick={() => {
              if (isSelected) return;

              // 1. Instantly update local state for a snap-fast UI
              setBallkid((prev) => ({ ...prev, preferred_position: pos }));

              // 2. Send the update to the backend silently
              updateBallkid(ballkid, { preferred_position: pos, })
                .catch(() => {
                  // Revert back if request fails
                  setBallkid((prev) => ({
                    ...prev,
                    preferred_position: ballkid.preferred_position,
                  }));
                });
            }}
          >
            {pos}
          </Button>
        );
      })}
    </Box>
  );
}

function renderPosition(ballkid, setUpdated) {
  const POSITIONS = ["Back", "Net"];

  return (
    <Box
      sx={{
        display: "flex",
        flexWrap: "wrap",
        gap: 1,
        alignItems: "center",
        pt: 0.25,
      }}
    >
      {POSITIONS.map((pos) => {
        const isSelected = ballkid.position === pos;
        return (
          <Button
            key={pos}
            size="small"
            variant={isSelected ? "contained" : "outlined"}
            color={isSelected ? "primary" : "inherit"}
            disableElevation
            sx={{
              borderRadius: "16px",
              textTransform: "none",
              px: 1.5,
              py: 0.25,
              fontSize: "0.8125rem",
              fontWeight: isSelected ? 600 : 400,
              opacity: isSelected ? 1 : 0.7,
              "&:hover": { opacity: 1 },
            }}
            onClick={() => {
              if (isSelected) return;
              updateBallkid(ballkid, { position: pos, })
                .then(() => setUpdated(true));
            }}
          >
            {pos}
          </Button>
        );
      })}
    </Box>
  );
}

function renderTeam(ballkid, teams = [], setUpdated) {
  const currentTeam = ballkid.current_team || "";

  const handleTeamChange = (teamNum) => {
    updateBallkid(ballkid, { current_team: Number(teamNum), })
      .then(() => setUpdated(true));
  };

  const handleSelectChange = (e) => {
    const val = e.target.value;
    if (val === "UNASSIGN") {
      handleTeamChange(0);
    } else {
      handleTeamChange(val);
    }
  };

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: { xs: "column", sm: "row" },
        alignItems: { xs: "stretch", sm: "center" },
        gap: 1.25,
        width: { xs: "100%", sm: "auto" },
      }}
    >
      {/* Team Dropdown */}
      <TextField
        select
        size="small"
        value={currentTeam === 0 ? "" : currentTeam}
        onChange={handleSelectChange}
        displayEmpty
        sx={{
          minWidth: { xs: "100%", sm: 160 },
          "& .MuiOutlinedInput-root": {
            borderRadius: 2,
            fontSize: "0.875rem",
            backgroundColor: "#fff",
          },
        }}
      >
        <MenuItem value="" disabled>
          <em>Select Team</em>
        </MenuItem>
        {(teams ?? []).map((team) => (
          <MenuItem key={team} value={team}>
            Team {team}
          </MenuItem>
        ))}
        {currentTeam !== 0 && currentTeam !== "" && (
          <MenuItem value="UNASSIGN" sx={{ color: "error.main", fontWeight: 500 }}>
            Unassign Team
          </MenuItem>
        )}
      </TextField>

      {/* Explicit Create New Team Action */}
      <Button
        size="small"
        variant="outlined"
        color="primary"
        startIcon={<Add fontSize="small" />}
        sx={{
          borderRadius: 2,
          textTransform: "none",
          fontWeight: 600,
          py: 0.75,
          px: 1.5,
          fontSize: "0.8125rem",
          whiteSpace: "nowrap",
          width: { xs: "100%", sm: "auto" },
        }}
        onClick={() => handleTeamChange((teams ?? []).length + 1)}
      >
        Create New Team
      </Button>
    </Box>
  );
}

export function FinalsHistoryTable({ pk }) {
  const [finals, setFinals] = useState([]);
  const [analytics, setAnalytics] = useState([]);

  useEffect(() => {
    api(`/api/get-finals-history/${pk}`)
      .then((data) => setFinals(data))
      .catch((error) => window.alert(error.message));

    api(`/api/get-finals-analytics/${pk}`)
      .then((data) => setAnalytics(data))
      .catch((error) => window.alert(error.message));
  }, [pk]);

  return (
    <Grid item xs={12} md={6.5}>
      <Typography variant="h6" sx={MARGINS}>
        Previous Years' Finals:
      </Typography>
      {finals.length === 0 ? (
        <div className="ballkid-profile-empty">No finals history to show.</div>
      ) : (
        <Box>
          <Typography variant="subtitle1" fontWeight="medium">
            Aggregated:
          </Typography>
          <TableContainer sx={{ mb: 5 }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell align="center"></TableCell>
                  {analytics.map((analytic) => (
                    <TableCell key={analytic.match_type} align="center">
                      {analytic.match_type}
                    </TableCell>
                  ))}
                </TableRow>
              </TableHead>
              <TableBody>
                <TableRow>
                  <TableCell align="center" sx={{ fontWeight: "medium" }}>
                    Count
                  </TableCell>
                  {analytics.map((analytic) => (
                    <TableCell
                      key={`${analytic.match_type}_count`}
                      align="center"
                    >
                      {analytic.count}
                    </TableCell>
                  ))}
                </TableRow>
                <TableRow>
                  <TableCell align="center" sx={{ fontWeight: "medium" }}>
                    Most Recent Year
                  </TableCell>
                  {analytics.map((analytic) => (
                    <TableCell
                      key={`${analytic.match_type}_last_year`}
                      align="center"
                    >
                      {analytic.last_year}
                    </TableCell>
                  ))}
                </TableRow>
              </TableBody>
            </Table>
          </TableContainer>

          <Typography variant="subtitle1" fontWeight="medium">
            Detailed History:
          </Typography>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell align="center">Year</TableCell>
                  <TableCell align="center">Match Type</TableCell>
                  <TableCell align="center">Position</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {finals.map((final) => (
                  <TableRow key={final.id}>
                    <TableCell align="center">{final.year}</TableCell>
                    <TableCell align="center">{final.match_type}</TableCell>
                    <TableCell align="center">{final.position}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Box>
      )}
    </Grid>
  );
}

export function renderBallkidCutHistory(cuts) {
  return (
    <Grid item xs={12} md={6.5}>
      <Typography variant="h6" sx={MARGINS}>
        Previous Years' Cuts:
      </Typography>
      {cuts.length === 0 ? (
        <Typography>No cut history to show.</Typography>
      ) : (
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell align="center">Year</TableCell>
                <TableCell align="center">Furthest Day</TableCell>
                <TableCell align="center">Self-Cut?</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {cuts.map((cut) => (
                <TableRow key={cut.id}>
                  <TableCell align="center">{cut.year}</TableCell>
                  <TableCell align="center">{cut.furthest_day}</TableCell>
                  <TableCell align="center">
                    {cut.self_cut ? "Yes" : "No"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </Grid>
  );
}

function renderRatingsCaptainSection(ballkid, ballkidGroup, params) {
  const pk = getLocalStorage("ballkid_id");

  return (
    <Grid item xs={12} lg={6} sx={{ mx: 1 }}>
      <Button
        size="small"
        variant="outlined"
        component={RouterLink}
        to={`/ratings?rater=${ballkid.id}`}
        endIcon={<Shortcut />}
        sx={{ my: 1 }}
      >
        View all {params.num_rater_ratings} rating(s) by{" "}
        {pk === ballkid.id ? "me" : `this ${ballkidGroup}`}
      </Button>

      <Typography variant="body1">
        Reviewer average: {Number(params.rater_raw_avg).toFixed(3)}
      </Typography>
      <Typography variant="body1">
        Reviewer standard deviation: {Number(params.rater_raw_stdev).toFixed(3)}
      </Typography>

      {params.rater_scale == null ? (
        ""
      ) : (
        <div>
          <Typography variant="body1">
            Reviewer scale: {Number(params.rater_scale).toFixed(3)}
          </Typography>
          <Typography variant="body1">
            Reviewer offset: {Number(params.rater_offset).toFixed(3)}
          </Typography>
          <Typography variant="body1">
            Distance to ideal:{" "}
            {Number(params.rater_distance_to_ideal).toFixed(3)}
          </Typography>

          <RaterParamsChart
            captainData={[
              {
                label: "Captain",

                data: [
                  { x: 0.5, y: params.rater_scale * 0.5 + params.rater_offset },
                  { x: 5, y: params.rater_scale * 5 + params.rater_offset },
                ],
                borderColor: CHART_COLORS[11],
                backgroundColor: `${CHART_COLORS[11]}50`,
              },
            ]}
            sx={{ mb: 2 }}
          />
        </div>
      )}
    </Grid>
  );
}

function renderRatingsBallkidSection(ballkid, params) {
  return (
    <>
      <Grid item xs={12} lg={5.5} sx={{ mx: 1 }}>
        {params.ratee_improvement == null ? (
          <Typography color="text.secondary" variant="body2">
            Calibration statistics are not available yet.
          </Typography>
        ) : (
          <>
            {params.num_ratee_ratings >= NUM_RATINGS_WARNING_THRESHOLD &&
            params.num_raters >= NUM_RATERS_WARNING_THRESHOLD ? (
              ""
            ) : (
              <Alert severity="warning" sx={{ my: 1 }}>
                Note: This ballkid only had {params.num_raters} rater(s) and
                received a total of {params.num_ratee_ratings} rating(s).
              </Alert>
            )}
            <Typography variant="body1">
              Ballkid calibrated average:{" "}
              {Number(params.ratee_calibrated_avg).toFixed(3)}
            </Typography>
            <Typography variant="body1">
              Ballkid calibrated standard deviation:{" "}
              {Number(params.ratee_calibrated_stdev).toFixed(3)}
            </Typography>
            <Typography variant="body1">
              Ballkid improvement: {Number(params.ratee_improvement).toFixed(3)}
            </Typography>
            <Typography variant="body1">
              Ballkid offset: {Number(params.ratee_offset).toFixed(3)}
            </Typography>

            <BallkidParamsChart
              offset={params.ratee_offset}
              improvement={params.ratee_improvement}
              sx={{ mb: 2 }}
            />
          </>
        )}
      </Grid>
      <Grid item xs={12}>
        <BallkidRatingsList ballkid={ballkid} totalCount={params.num_ratee_ratings} />
      </Grid>
    </>
  );
}

function BallkidRatingsList({ ballkid, totalCount }) {
  const [mode, setMode] = useState("all");
  const [ratings, setRatings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const myBallkidId = getBallkidId();

  useEffect(() => {
    let cancelled = false;

    if (mode === "my" && myBallkidId == null) {
      setRatings([]);
      setLoading(false);
      setError("");
      return undefined;
    }

    setLoading(true);
    setError("");

    const endpoint =
      mode === "my"
        ? `/api/my-ratings/${myBallkidId}`
        : `/api/ratings/${getCurrentYear()}`;

    api(endpoint)
      .then((data) => {
        if (cancelled) return;
        const targetId = Number(ballkid.id);
        const matchingRatings = (Array.isArray(data) ? data : [])
          .filter((rating) => Number(rating.ratee) === targetId)
          .sort((a, b) => {
            const dateOrder = String(b.date || "").localeCompare(
              String(a.date || "")
            );
            return dateOrder || Number(b.id) - Number(a.id);
          });
        setRatings(matchingRatings);
      })
      .catch((requestError) => {
        if (!cancelled) {
          setRatings([]);
          setError(requestError.message || "Could not load ratings.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [ballkid.id, mode, myBallkidId]);

  const formatDate = (date) => {
    if (!date) return "";
    const parsed = new Date(`${date}T12:00:00`);
    return Number.isNaN(parsed.getTime())
      ? date
      : parsed.toLocaleDateString(undefined, {
          month: "short",
          day: "numeric",
          year: "numeric",
        });
  };

  const categories = [
    ["athleticism_rating", "Athleticism"],
    ["rolling_rating", "Rolling"],
    ["awareness_rating", "Awareness"],
    ["decision_rating", "Decision-making"],
    ["effort_rating", "Effort"],
  ];

  return (
    <Box sx={{ mt: 1, width: "100%" }}>
      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 1,
          mb: 2,
        }}
      >
        <Button
          size="small"
          variant={mode === "all" ? "contained" : "outlined"}
          onClick={() => setMode("all")}
        >
          All ratings ({paramsCount(totalCount)})
        </Button>
        <Button
          size="small"
          variant={mode === "my" ? "contained" : "outlined"}
          onClick={() => setMode("my")}
        >
          My ratings ({Number(ballkid.num_my_ratings) || 0})
        </Button>
        <Typography variant="body2" color="text.secondary" sx={{ ml: "auto" }}>
          {loading ? "Loading…" : `${ratings.length} rating(s)`}
        </Typography>
      </Box>

      {error ? (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      ) : null}

      {loading ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 3 }}>
          <CircularProgress size={28} />
        </Box>
      ) : mode === "my" && myBallkidId == null ? (
        <Typography color="text.secondary" variant="body2">
          Link a ballkid profile to your login to view your ratings for this
          ballkid.
        </Typography>
      ) : error ? null : ratings.length === 0 ? (
        <Box
          sx={{
            border: 1,
            borderColor: "divider",
            borderRadius: 2,
            px: 2,
            py: 3,
            textAlign: "center",
          }}
        >
          <Typography color="text.secondary" variant="body2">
            {mode === "my"
              ? "You haven't submitted a rating for this ballkid this season."
              : "No ratings for this ballkid this season."}
          </Typography>
        </Box>
      ) : (
        <Box sx={{ display: "grid", gap: 1.5 }}>
          {ratings.map((rating) => (
            <Box
              key={rating.id}
              sx={{
                border: 1,
                borderColor: "divider",
                borderRadius: 2,
                p: { xs: 1.5, sm: 2 },
                backgroundColor: "background.paper",
              }}
            >
              <Box
                sx={{
                  display: "flex",
                  flexWrap: "wrap",
                  alignItems: "center",
                  gap: 1,
                  mb: 1,
                }}
              >
                <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                  {rating.rater_name || "Ballcrew reviewer"}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {formatDate(rating.date)}
                </Typography>
                {rating.status && rating.status !== "Complete" ? (
                  <Typography variant="caption" color="text.secondary">
                    · {rating.status}
                  </Typography>
                ) : null}
                <Box sx={{ display: "flex", alignItems: "center", gap: 0.5, ml: { sm: "auto" } }}>
                  <Rating
                    value={rating.rating == null ? null : Number(rating.rating)}
                    precision={0.5}
                    size="small"
                    readOnly
                  />
                  <Typography variant="body2" fontWeight={600}>
                    {rating.rating == null ? "—" : Number(rating.rating).toFixed(1)}
                  </Typography>
                </Box>
              </Box>

              <Box
                sx={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: { xs: 1, sm: 2 },
                  mb: rating.comments ? 1 : 0,
                }}
              >
                {categories.map(([field, label]) =>
                  rating[field] == null ? null : (
                    <Box key={field} sx={{ minWidth: 105 }}>
                      <Typography variant="caption" color="text.secondary" display="block">
                        {label}
                      </Typography>
                      <Box sx={{ display: "flex", alignItems: "center", gap: 0.25 }}>
                        <Rating
                          value={Number(rating[field])}
                          precision={0.5}
                          size="small"
                          readOnly
                        />
                        <Typography variant="caption">
                          {Number(rating[field]).toFixed(1)}
                        </Typography>
                      </Box>
                    </Box>
                  )
                )}
              </Box>

              {rating.comments ? (
                <Typography
                  variant="body2"
                  sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
                >
                  {rating.comments}
                </Typography>
              ) : null}
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}

function paramsCount(value) {
  return Number.isFinite(Number(value)) ? Number(value) : 0;
}

function RatingSection({ ballkid }) {
  const [params, setParams] = useState({});

  const ballkidGroup = ballkid.is_chairperson
    ? "chairperson"
    : ballkid.is_captain
    ? "captain"
    : "ballkid";

  useEffect(() => {
    api(`/api/calibration-parameters/${ballkid.id}`)
      .then((data) => setParams(data))
      .catch((error) => window.alert(error.message));
  }, [ballkid.id]);

  return (
    <ProfileCard title="Ratings" padded>
      <Grid container>
        {ballkidGroup === "ballkid"
          ? ""
          : renderRatingsCaptainSection(ballkid, ballkidGroup, params)}

        {ballkidGroup === "chairperson"
          ? ""
          : renderRatingsBallkidSection(ballkid, params)}
      </Grid>
    </ProfileCard>
  );
}

// Reusable paper & slot styling for both menus
const menuPaperProps = {
  elevation: 3,
  sx: {
    borderRadius: 2.5,
    minWidth: 190,
    mt: 0.5,
    boxShadow:
      "0px 4px 20px rgba(0, 0, 0, 0.08), 0px 1px 4px rgba(0, 0, 0, 0.04)",
    "& .MuiMenuItem-root": {
      py: 1,
      px: 2,
      fontFamily: "inherit",
      fontSize: "0.875rem",
      fontWeight: 500,
      gap: 1.25,
      borderRadius: 1.5,
      mx: 0.75,
      my: 0.25,
      "& .MuiTypography-root": {
        fontFamily: "inherit",
        fontSize: "0.875rem",
        fontWeight: 500,
      },
      "& .MuiListItemIcon-root": {
        minWidth: "auto",
        color: "inherit",
      },
    },
  },
};

function ActiveOverflowMenu(props) {
  const ballkid = props.ballkid;
  const [anchorEl, setAnchorEl] = useState(null);

  return (
    <Box sx={{ position: "relative", zIndex: 10, display: "inline-block" }}>
      <IconButton
        onClick={(e) => {
          e.stopPropagation();
          setAnchorEl(e.currentTarget);
        }}
        sx={{
          color: "text.primary",
          backgroundColor: "rgba(0, 0, 0, 0.04)",
          "&:hover": { backgroundColor: "rgba(0, 0, 0, 0.08)" },
        }}
      >
        <MoreVert />
      </IconButton>

      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={() => setAnchorEl(null)}
        PaperProps={menuPaperProps}
        slotProps={{
          root: {
            sx: { zIndex: 9999 },
          },
        }}
        transformOrigin={{ horizontal: "right", vertical: "top" }}
        anchorOrigin={{ horizontal: "right", vertical: "bottom" }}
      >
        {ballkid.is_captain ? (
          <MenuItem
            onClick={() => {
              setAnchorEl(null);
              updateBallkid(ballkid, { is_captain: false, })
                .then(() => props.setUpdated(true));
            }}
          >
            <ListItemIcon>
              <ArrowCircleDown fontSize="small" />
            </ListItemIcon>
            <ListItemText>Demote from Captain</ListItemText>
          </MenuItem>
        ) : (
          <MenuItem
            onClick={() => {
              setAnchorEl(null);
              updateBallkid(ballkid, { is_captain: true, })
                .then(() => props.setUpdated(true));
            }}
          >
            <ListItemIcon>
              <ArrowCircleUp fontSize="small" />
            </ListItemIcon>
            <ListItemText>Promote to Captain</ListItemText>
          </MenuItem>
        )}

        <MenuItem
          onClick={() => {
            setAnchorEl(null);
            updateBallkid(ballkid, { is_active: false, })
              .then(() => props.setUpdated(true));
          }}
        >
          <ListItemIcon>
            <Archive fontSize="small" />
          </ListItemIcon>
          <ListItemText>Archive</ListItemText>
        </MenuItem>

        <MenuItem
          sx={{
            color: "error.main",
            "&:hover": { backgroundColor: "error.lighter" },
          }}
          onClick={() => {
            setAnchorEl(null);
            updateBallkid(ballkid, { is_cut: true, })
              .then(() => props.setUpdated(true));
          }}
        >
          <ListItemIcon sx={{ color: "error.main !important" }}>
            <Dangerous fontSize="small" />
          </ListItemIcon>
          <ListItemText>Cut</ListItemText>
        </MenuItem>
        <MenuItem
          sx={{
            color: "error.main",
            "&:hover": { backgroundColor: "error.lighter" },
          }}
          onClick={() => {
            setAnchorEl(null);
            updateBallkid(ballkid, { is_banned: !ballkid.is_banned })
              .then(() => props.setUpdated(true))
              .catch((error) => window.alert(error.message));
          }}
        >
          <ListItemIcon sx={{ color: "error.main !important" }}>
            <PriorityHigh fontSize="small" />
          </ListItemIcon>
          <ListItemText>
            {ballkid.is_banned ? "Remove Ban" : "Ban Ballcrew"}
          </ListItemText>
        </MenuItem>
      </Menu>
    </Box>
  );
}

function InactiveOverflowMenu(props) {
  const ballkid = props.ballkid;
  const isActive = ballkid.is_active === true || ballkid.is_active === "true";
  const [anchorEl, setAnchorEl] = useState(null);

  return (
    <Box sx={{ position: "relative", zIndex: 10, display: "inline-block" }}>
      <IconButton
        onClick={(e) => {
          e.stopPropagation();
          setAnchorEl(e.currentTarget);
        }}
        sx={{
          color: "text.primary",
          backgroundColor: "rgba(0, 0, 0, 0.04)",
          "&:hover": { backgroundColor: "rgba(0, 0, 0, 0.08)" },
        }}
      >
        <MoreVert />
      </IconButton>
      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={() => setAnchorEl(null)}
        PaperProps={menuPaperProps}
        slotProps={{
          root: {
            sx: { zIndex: 9999 },
          },
        }}
        transformOrigin={{ horizontal: "right", vertical: "top" }}
        anchorOrigin={{ horizontal: "right", vertical: "bottom" }}
      >
        {String(ballkid.is_cut) === "true" ? (
          <MenuItem
            onClick={() => {
              setAnchorEl(null);
              updateBallkid(ballkid, { is_cut: false, })
                .then(() => props.setUpdated(true));
            }}
          >
            <ListItemIcon>
              <ReportOff fontSize="small" />
            </ListItemIcon>
            <ListItemText>Un-cut</ListItemText>
          </MenuItem>
        ) : !isActive ? (
          <MenuItem
            onClick={() => {
              setAnchorEl(null);
              updateBallkid(ballkid, { is_active: true, })
                .then(() => props.setUpdated(true));
            }}
          >
            <ListItemIcon>
              <Unarchive fontSize="small" />
            </ListItemIcon>
            <ListItemText>Un-archive</ListItemText>
          </MenuItem>
        ) : null}
        <MenuItem
          sx={{
            color: "error.main",
            "&:hover": { backgroundColor: "error.lighter" },
          }}
          onClick={() => {
            setAnchorEl(null);
            updateBallkid(ballkid, { is_banned: !ballkid.is_banned })
              .then(() => props.setUpdated(true))
              .catch((error) => window.alert(error.message));
          }}
        >
          <ListItemIcon sx={{ color: "error.main !important" }}>
            <PriorityHigh fontSize="small" />
          </ListItemIcon>
          <ListItemText>
            {ballkid.is_banned ? "Remove Ban" : "Ban Ballcrew"}
          </ListItemText>
        </MenuItem>
      </Menu>
    </Box>
  );
}

function DropdownComments({ ballkid, commentType, setSuccessMsg, setErrorMsg }) {
  const isCheckout = commentType === "checkout";
  const defaultVal = isCheckout ? ballkid.checkout_comments : ballkid.last_day;
  const options = isCheckout ? CHECKOUT_OPTIONS : LAST_DAY_OPTIONS;

  const [value, setValue] = useState(defaultVal ?? "");
  const [loading, setLoading] = useState(false);

  const handleChange = (event) => {
    const newVal = event.target.value;
    setValue(newVal);
    setLoading(true);

    const commentsBody = isCheckout
      ? { checkout_comments: newVal }
      : { last_day: newVal };

    updateBallkid(ballkid, { ...commentsBody, })
      .then(() => setSuccessMsg("Updated successfully!"))
      .catch((error) => setErrorMsg(error.message))
      .finally(() => setLoading(false));
  };

  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
      <TextField
        select
        size="small"
        value={value}
        onChange={handleChange}
        disabled={loading}
        sx={{
          minWidth: 160,
          "& .MuiOutlinedInput-root": {
            borderRadius: 2,
            fontSize: "0.875rem",
            backgroundColor: "#fff",
          },
        }}
      >
        <MenuItem value="">
          <em>None</em>
        </MenuItem>
        {options.map((option) => (
          <MenuItem key={option} value={option}>
            {option}
          </MenuItem>
        ))}
      </TextField>
      {loading && <CircularProgress size={18} />}
    </Box>
  );
}

function Comments({ ballkid, setSuccessMsg, setErrorMsg }) {
  const [editing, setEditing] = useState(false);
  const [savedComments, setSavedComments] = useState(ballkid.comments ?? "");
  const [comments, setComments] = useState(ballkid.comments ?? "");
  const commentsInput = useRef(null);

  const handleSave = () => {
    updateBallkid(ballkid, { comments })
      .then(() => {
        setSuccessMsg("Comments saved!");
        setEditing(false);
        setSavedComments(comments);
      })
      .catch((error) => setErrorMsg(error.message));
  };

  if (!editing) {
    return (
      <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
        <Typography
          variant="body2"
          sx={{
            color: savedComments ? "text.primary" : "text.secondary",
            fontStyle: savedComments ? "normal" : "italic",
          }}
        >
          {savedComments || "No comments added."}
        </Typography>
        <IconButton
          size="small"
          onClick={() => {
            setEditing(true);
            setTimeout(() => commentsInput.current?.focus(), 100);
          }}
          sx={{ color: "text.secondary", "&:hover": { color: "primary.main" } }}
        >
          <Tooltip title="Edit comment">
            <Edit fontSize="small" />
          </Tooltip>
        </IconButton>
      </Box>
    );
  }

  return (
    <Box sx={{ display: "flex", alignItems: "flex-start", gap: 1, width: "100%", mt: 0.5 }}>
      <TextField
        fullWidth
        multiline
        size="small"
        variant="outlined"
        value={comments}
        inputRef={commentsInput}
        onChange={(e) => setComments(e.target.value)}
        sx={{
          "& .MuiOutlinedInput-root": {
            borderRadius: 2,
            fontSize: "0.875rem",
          },
        }}
      />
      <IconButton size="small" color="primary" onClick={handleSave}>
        <Tooltip title="Save">
          <Done fontSize="small" />
        </Tooltip>
      </IconButton>
      <IconButton
        size="small"
        onClick={() => {
          setComments(savedComments);
          setEditing(false);
        }}
      >
        <Tooltip title="Cancel">
          <Close fontSize="small" />
        </Tooltip>
      </IconButton>
    </Box>
  );
}

export function AggregateMetrics({ pk }) {
  const [metrics, setMetrics] = useState([]);
  const [averages, setAverages] = useState();
  const [checkinTimeMetrics, setCheckinTimeMetrics] = useState();
  const [loading, setLoading] = useState(true);

  const isChairperson = getLocalStorage("group") === "chairperson";

  useEffect(() => {
    api(`/api/get-checkin-court-analytics/${pk}`)
      .then((data) => setMetrics(data))
      .catch((error) => window.alert(error.message));

    api(`/api/get-average-checkin-time/${pk}`)
      .then((data) => setCheckinTimeMetrics(data))
      .catch((error) => window.alert(error.message));

    if (isChairperson) {
      api("/api/get-average-court-leaderboard")
        .then((data) => setAverages(data))
        .catch((error) => window.alert(error.message))
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [pk, isChairperson]);

  // Helper to format the Chairperson averages next to the ballkid's metrics
  const formatValue = (ballkidVal, avgVal) => {
    return isChairperson && avgVal ? `${ballkidVal} (Avg: ${avgVal})` : ballkidVal;
  };

  return loading ? (
    <CircularProgress size={30} sx={{ display: "block", m: 2 }} />
  ) : (
    <>
      <ProfileInfoRow
        label="Total Time Checked In"
        value={formatValue(
          getDurationStr(getTimeFloat(metrics.checkin_duration)),
          averages ? getDurationStr(parseFloat(averages.checkin_avg) / 3600) : null
        )}
      />

      <ProfileInfoRow
        label="Total Days Checked In"
        value={formatValue(
          metrics.checkin_days,
          averages ? Number(averages.days_avg).toFixed(1) : null
        )}
      />

      <ProfileInfoRow
        label="Average Time Checked In Per Day"
        value={formatValue(
          getDurationStr(getTimeFloat(metrics.checkin_duration) / metrics.checkin_days),
          averages ? getDurationStr(parseFloat(averages.checkin_avg) / 3600 / averages.days_avg) : null
        )}
      />

      <ProfileInfoRow
        label="Average Check-in Time"
        value={formatValue(
          getTimeStr(parseFloat(checkinTimeMetrics?.ballkid) / 3600),
          checkinTimeMetrics ? getTimeStr(parseFloat(checkinTimeMetrics?.average) / 3600) : null
        )}
      />

      <ProfileInfoRow
        label="Average Check-out Time"
        value={formatValue(
          getTimeStr(
            parseFloat(checkinTimeMetrics?.ballkid) / 3600 +
              getTimeFloat(metrics.checkin_duration) / metrics.checkin_days
          ),
          checkinTimeMetrics && averages
            ? getTimeStr(
                parseFloat(checkinTimeMetrics?.average) / 3600 +
                  parseFloat(averages.checkin_avg) / 3600 / averages.days_avg
              )
            : null
        )}
      />

      <ProfileInfoRow
        label="Total Time on Court"
        value={formatValue(
          getDurationStr(getTimeFloat(metrics.court_duration)),
          averages ? getDurationStr(parseFloat(averages.court_avg) / 3600) : null
        )}
      />

      <ProfileInfoRow
        label="% Time on Court"
        value={formatValue(
          getTimeFloat(metrics.checkin_duration) === 0
            ? "0%"
            : toPercent(
                getTimeFloat(metrics.court_duration) /
                  getTimeFloat(metrics.checkin_duration)
              ),
          averages && parseFloat(averages.checkin_avg) > 0
            ? toPercent(
                parseFloat(averages.court_avg) /
                  parseFloat(averages.checkin_avg)
              )
            : "0%"
        )}
      />
    </>
  );
}

export default function BallkidPageChairperson(props) {
  const [ballkid, setBallkid] = useState(null);
  const [updated, setUpdated] = useState(false);
  const [teams, setTeams] = useState([]);
  const [loadState, setLoadState] = useState("loading");

  const [cuts, setCuts] = useState([]);

  const [successMsg, setSuccessMsg] = useState();
  const [errorMsg, setErrorMsg] = useState();
  const [tab, setTab] = useState("info");

  const isMobile = useIsMobile();
  const location = useLocation();
  const { backTo, backLabel } = useProfileBackLink();
  const { pk: pkParam } = useParams();
  const myBallkidId = getBallkidId();
  const isSuperuser = getIsSuperuser();
  const onMeRoute =
    location.pathname === "/me" || location.pathname.endsWith("/me");
  const pk = onMeRoute
    ? myBallkidId
    : pkParam
    ? parseInt(pkParam, 10)
    : myBallkidId;

  const loadAttempt = useRef(0);
  const loadedPkRef = useRef(null);

  useEffect(() => {
    // A superuser can inspect individual ballkid profiles without having
    // a personal Ballkid record. The /me route still requires that link.
    if (
      !Number.isFinite(pk) ||
      (myBallkidId === null && !(isSuperuser && !onMeRoute))
    ) {
      setLoadState("no_link");
      setBallkid(null);
      loadedPkRef.current = null;
      return;
    }

    const attempt = ++loadAttempt.current;
    const isNewProfile = loadedPkRef.current !== pk;
    if (isNewProfile) {
      setLoadState("loading");
      setBallkid(null);
    }

    const profileUrl =
      myBallkidId == null
        ? `/api/get-ballkid/${pk}`
        : `/api/get-ballkid/${pk}/${myBallkidId}`;

    api(profileUrl)
      .then((data) => {
        if (attempt !== loadAttempt.current) {
          return;
        }
        setBallkid(data);
        loadedPkRef.current = pk;
        setLoadState("ready");
      })
      .catch(() => {
        if (attempt !== loadAttempt.current) {
          return;
        }
        if (isNewProfile) {
          setBallkid(null);
          setLoadState("error");
        }
      });

    api("/api/calc-num-teams")
      .then((data) => setTeams(Array.isArray(data?.teams) ? data.teams : []))
      .catch((error) => window.alert(error.message));

    api(`/api/get-cut-history/${pk}`)
      .then((data) => setCuts(data))
      .then(() => setUpdated(false))
      .catch((error) => window.alert(error.message));
  }, [updated, pk, myBallkidId]);

  if (loadState === "no_link") {
    if (onMeRoute && isSuperuser) {
      return (
        <ProfileErrorState>
          This superuser account is not linked to a personal Ballkid profile.
          You can still use your chairperson and administration features; a
          Ballkid profile is only available when an account is linked to a
          Ballkid record.
        </ProfileErrorState>
      );
    }

    return (
      <ProfileErrorState>
        No ballkid is linked to this login. For local dev, run{" "}
        <code>python manage.py create_dev_user</code>, then log out and log in
        again.
      </ProfileErrorState>
    );
  }

  if (loadState === "error") {
    return (
      <ProfileErrorState>
        Could not load this profile (check that the Django server is running on
        port 8000). Log out and back in, or open the ballkid from the roster.
      </ProfileErrorState>
    );
  }

  if (loadState === "loading" || ballkid == null) {
    return <ProfileLoadingState />;
  }

  const isCaptainOrChair = ballkid.is_captain || ballkid.is_chairperson;
  const visibleTabs = ballkid.is_active
    ? CHAIR_TABS.flatMap((t) =>
        t.id === "ratings" && isCaptainOrChair
          ? [t, { id: "feedback", label: "Crew feedback" }]
          : [t]
      )
    : CHAIR_TABS.filter((t) => t.id === "info" || t.id === "cuts");

  return (
    <ProfilePageShell>
      <div className="ballkid-profile-alerts">
        <Alerts
          successMsg={successMsg}
          errorMsg={errorMsg}
          setSuccessMsg={setSuccessMsg}
          setErrorMsg={setErrorMsg}
        />
      </div>

      <ProfileBrandedHero
        ballkid={ballkid}
        backTo={backTo}
        backLabel={backLabel}
        nameExtra={profileOverflowMenu(ballkid, setUpdated)}
        status={profileHeaderStatus(ballkid)}
        actions={profileHeaderActions(
          ballkid,
          setUpdated,
          setErrorMsg,
          setSuccessMsg
        )}
      />

      <ProfileTabs tabs={visibleTabs} active={tab} onChange={setTab} />

      <ProfileContent>
        <ProfilePanel id="info" active={tab}>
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
            <ProfileInfoRow label="Preferred position" stack>
              {renderPreferredPosition(ballkid, setBallkid)}
            </ProfileInfoRow>
          </ProfileCard>

          {ballkid.is_cut || !ballkid.is_active ? null : (
            <ProfileCard title="Current tournament">
              <ProfileInfoRow label="Position">
                {renderPosition(ballkid, setUpdated)}
              </ProfileInfoRow>
              <ProfileInfoRow label="Current team">
                {renderTeam(ballkid, teams, setUpdated)}
              </ProfileInfoRow>
            </ProfileCard>
          )}

          {!ballkid.is_active ? null : (
            <ProfileCard title="Comments & tickets">
              <ProfileInfoRow label="Tickets used">
                <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                  <Typography variant="body2" fontWeight="600" sx={{ minWidth: 16 }}>
                    {ballkid.num_tickets}
                  </Typography>
                  <IconButton
                    disabled={ballkid.num_tickets === 0}
                    size="small"
                    onClick={() => {
                      const newTickets = ballkid.num_tickets - 1;

                      // 1. Instantly update local state
                      setBallkid((prev) => ({ ...prev, num_tickets: newTickets }));

                      // 2. Send background patch request
                      updateBallkid(ballkid, { num_tickets: newTickets, })
                        .catch(() => {
                          // Revert on error
                          setBallkid((prev) => ({ ...prev, num_tickets: ballkid.num_tickets }));
                          setErrorMsg("Failed to update ticket count.");
                        });
                    }}
                    sx={{ p: 0.5 }}
                  >
                    <RemoveCircle fontSize="small" />
                  </IconButton>
                  <IconButton
                    size="small"
                    onClick={() => {
                      const newTickets = ballkid.num_tickets + 1;
                      
                      // 1. Instantly update local state so UI responds immediately
                      setBallkid((prev) => ({ ...prev, num_tickets: newTickets }));

                      // 2. Send the request to the backend silently in the background
                      updateBallkid(ballkid, { num_tickets: newTickets, })
                        .catch(() => {
                          // Optional: Revert local state if the server request fails
                          setBallkid((prev) => ({ ...prev, num_tickets: ballkid.num_tickets }));
                          setErrorMsg("Failed to update ticket count.");
                        });
                    }}
                    sx={{ p: 0.5 }}
                  >
                    <AddCircle fontSize="small" />
                  </IconButton>
                </Box>
              </ProfileInfoRow>

              <ProfileInfoRow label="Last day">
                <DropdownComments
                  ballkid={ballkid}
                  commentType="last_day"
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </ProfileInfoRow>

              <ProfileInfoRow label="Today's checkout time">
                <DropdownComments
                  ballkid={ballkid}
                  commentType="checkout"
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </ProfileInfoRow>

              <ProfileInfoRow label="Other comments">
                <Comments
                  ballkid={ballkid}
                  setSuccessMsg={setSuccessMsg}
                  setErrorMsg={setErrorMsg}
                />
              </ProfileInfoRow>
            </ProfileCard>
          )}
        </ProfilePanel>

        {ballkid.is_active ? (
          <>
            <ProfilePanel id="ratings" active={tab}>
              <RatingSection ballkid={ballkid} />
            </ProfilePanel>

            {isCaptainOrChair ? (
              <ProfilePanel id="feedback" active={tab}>
                <ProfileCard title="Crew feedback" padded>
                  <CaptainFeedbackSection captainId={ballkid.id} />
                </ProfileCard>
              </ProfilePanel>
            ) : null}

            <ProfilePanel id="analytics" active={tab}>
              <ProfileCard title="Season stats">
                <AggregateMetrics pk={pk} />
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
              <ProfileCard title="Court time">
                <div className="ballkid-profile-chart-wrap">
                  <CourtHistoryChart pk={pk} />
                </div>
              </ProfileCard>
            </ProfilePanel>

            <ProfilePanel id="history" active={tab}>
              <ProfileCard title="Finals history" padded>
                <FinalsHistoryTable pk={pk} />
              </ProfileCard>
            </ProfilePanel>
          </>
        ) : null}

        <ProfilePanel id="cuts" active={tab}>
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
