import React, { useEffect } from "react";
import { BrowserRouter as Router, Route, Routes } from "react-router-dom";

import BallkidList from "./lists/BallkidList";
import BallkidHomePage from "./BallkidHomePage";
import ChairpersonHomePage from "./ChairpersonHomePage";
import BallkidPage from "./ballkid/BallkidPage";
import TeamsPage from "./teams/TeamsPage";
import TeamsPageChairpersonDesktop from "./teams/TeamsPageChairpersonDesktop";
import TeamsPageChairpersonMobile from "./teams/TeamsPageChairpersonMobile";
import CutPageMobile from "./lists/CutPageMobile";
import CutPageDesktop from "./lists/CutPageDesktop";
import Navbar from "./Navbar";
import CheckinPage from "./lists/CheckinPage";
import SchedulePage from "./schedule/SchedulePage";
import PracticeSchedulePage from "./schedule/PracticeSchedulePage";
import DebugPage from "./settings/DebugPage";
import DatabaseQueryPage from "./settings/DatabaseQueryPage";
import LoginPage from "./auth/LoginPage";
import ForgotPasswordPage from "./auth/ForgotPasswordPage";
import ResetPasswordComplete from "./auth/ResetPasswordComplete";
import ResetPassword from "./auth/ResetPassword";
import ResetEmailSent from "./auth/ResetEmailSent";
import BallkidPageChairperson from "./ballkid/BallkidPageChairperson";
import FinalsTeamsPage from "./teams/FinalsTeamsPage";
import RatingsPage from "./ratings/RatingsPage";
import MyRatingsPage from "./ratings/MyRatingsPage";
import SchedulePageChairperson from "./schedule/SchedulePageChairperson";
import RateByNamePage from "./ratings/RateByNamePage";
import RateByPastTeamPage from "./ratings/RateByPastTeamPage";
import RouteNotFound from "./RouteNotFound";
import BallkidPageCaptain from "./ballkid/BallkidPageCaptain";
import MyProfile from "./ballkid/MyProfile";
import Leaderboards from "./leaderboards/Leaderboards";
import CheckinLeaderboard from "./leaderboards/CheckinLeaderboard";
import CaptainLeaderboard from "./leaderboards/CaptainLeaderboard";
import CourtLeaderboard from "./leaderboards/CourtLeaderboard";
import BallkidLeaderboard from "./leaderboards/BallkidLeaderboard";
import TournamentSettings from "./settings/TournamentSettings";
import SeasonRolloverPage from "./settings/SeasonRolloverPage";
import ActionLogPage from "./settings/ActionLogPage";
import FinalsTeamsPageChairpersonMobile from "./teams/FinalsTeamsPageChairpersonMobile";
import FinalsTeamsPageChairpersonDesktop from "./teams/FinalsTeamsPageChairpersonDesktop";
import InactiveBallkidList from "./lists/InactiveBallkidList";
import RateByCurrentTeamsPage from "./ratings/RateByCurrentTeamsPage";
import FeedbackPage from "./settings/FeedbackPage";
import AccountSettings from "./settings/AccountSettings";
import TicketsPage from "./lists/TicketsPage";
import PastFinalsTeamsPage from "./teams/PastFinalsTeamsPage";
import AnnouncementsPage from "./settings/AnnouncementsPage";
import DailyCrewBriefingPage from "./settings/DailyCrewBriefingPage";
import PostTourneyPage from "./settings/PostTourneyPage";
import DirectMessagesPage from "./messaging/DirectMessagesPage";
import NotificationsPage from "./notifications/NotificationsPage";

// -- Ballcrew application feature --
import ApplicationPage from "./applications/ApplicationPage";
import SizingReportPage from "./applications/SizingReportPage";
import ApplicationsReviewPage from "./applications/ApplicationsReviewPage";
import ApplicationLaunchPage from "./applications/ApplicationLaunchPage";
import TryoutReviewPage from "./applications/TryoutReviewPage";
import ShiftGroupsPage from "./applications/ShiftGroupsPage";
import HandbookPage from "./applications/HandbookPage";
import ReferencePage from "./ReferencePage";
import TriviaPage from "./applications/TriviaPage";

import { useToken, getLocalStorage, getIsSuperuser, useIsMobile } from "./Utils";
import { setUnauthorizedHandler } from "./api";

function chairpersonRoutes(isMobile, setToken) {
  return (
    <Routes>
      <Route exact path="/" element={<ChairpersonHomePage />} />
      <Route path="/list" element={<BallkidList />} />
      <Route path="/ballkid/:pk" element={<BallkidPageChairperson />} />
      <Route path="/application-launch" element={<ApplicationLaunchPage />} />
      <Route path="/applications" element={<ApplicationsReviewPage />} />
      <Route path="/action-log" element={<ActionLogPage />} />
      <Route path="/checkin" element={<CheckinPage />} />
      <Route
        path="/cut"
        element={isMobile ? <CutPageMobile /> : <CutPageDesktop />}
      />
      <Route path="/debug" element={<DebugPage />} />
      <Route path="/database-query" element={<DatabaseQueryPage />} />
      <Route path="/feedback" element={<FeedbackPage />} />
      <Route path="/messages" element={<DirectMessagesPage />} />
      <Route path="/notifications" element={<NotificationsPage />} />
      <Route path="/nightly-brief" element={<DailyCrewBriefingPage />} />
      <Route path="/post-tourney" element={<PostTourneyPage />} />
      <Route path="/daily-briefing" element={<DailyCrewBriefingPage />} />
      <Route
        path="/finals-teams"
        element={
          isMobile ? (
            <FinalsTeamsPageChairpersonMobile />
          ) : (
            <FinalsTeamsPageChairpersonDesktop />
          )
        }
      />
      <Route path="/inactive" element={<InactiveBallkidList />} />
      <Route path="/leaderboards" element={<Leaderboards />} />
      <Route path="/leaderboards/checkin" element={<CheckinLeaderboard />} />
      <Route path="/leaderboards/captain" element={<CaptainLeaderboard />} />
      <Route path="/leaderboards/ballkid" element={<BallkidLeaderboard />} />
      <Route path="/leaderboards/court" element={<CourtLeaderboard />} />
      <Route path="/login" element={<LoginPage setToken={setToken} />} />
      <Route path="/me" element={<BallkidPageChairperson />} />
      <Route path="/my-ratings" element={<MyRatingsPage />} />
      <Route path="/past-finals" element={<PastFinalsTeamsPage />} />
      <Route path="/rate-by-name" element={<RateByNamePage />} />
      <Route path="/rate-by-team" element={<RateByCurrentTeamsPage />} />
      <Route path="/rate-by-past-team" element={<RateByPastTeamPage />} />
      <Route path="/ratings" element={<RatingsPage />} />
      <Route path="/schedule" element={<SchedulePageChairperson />} />
      <Route path="/practice-schedule" element={<PracticeSchedulePage />} />
      <Route path="/season-rollover" element={<SeasonRolloverPage />} />
      <Route path="/settings" element={<AccountSettings />} />
      <Route
        path="/teams"
        element={
          isMobile ? (
            <TeamsPageChairpersonMobile />
          ) : (
            <TeamsPageChairpersonDesktop />
          )
        }
      />
      <Route path="/tickets" element={<TicketsPage />} />
      <Route path="/reference" element={<ReferencePage />} />
      <Route
        path="/tournament-settings"
        element={<TournamentSettings />}
      />
      <Route path="/shift-groups" element={<ShiftGroupsPage />} />
      <Route path="/handbook" element={<HandbookPage />} />
      <Route path="/sizing-report" element={<SizingReportPage />} />
      <Route path="/trivia" element={<TriviaPage />} />
      <Route path="/tryout-review" element={<TryoutReviewPage />} />
      <Route path="/apply" element={<ApplicationPage />} />
      <Route path="*" element={<RouteNotFound />} />
      <Route path="/announcements" element={<AnnouncementsPage />} />
    </Routes>
  );
}

function captainRoutes(setToken) {
  return (
    <Routes>
      <Route exact path="/" element={<BallkidHomePage />} />
      <Route path="/list" element={<BallkidList />} />
      <Route path="/ballkid/:pk" element={<BallkidPageCaptain />} />
      <Route path="/feedback" element={<FeedbackPage />} />
      <Route path="/messages" element={<DirectMessagesPage />} />
      <Route path="/notifications" element={<NotificationsPage />} />
      <Route path="/nightly-brief" element={<DailyCrewBriefingPage />} />
      <Route path="/daily-briefing" element={<DailyCrewBriefingPage />} />
      <Route path="/login" element={<LoginPage setToken={setToken} />} />
      <Route path="/me" element={<MyProfile />} />
      <Route path="/my-ratings" element={<MyRatingsPage />} />
      <Route path="/rate-by-name" element={<RateByNamePage />} />
      <Route path="/rate-by-team" element={<RateByCurrentTeamsPage />} />
      <Route path="/rate-by-past-team" element={<RateByPastTeamPage />} />
      <Route path="/schedule" element={<SchedulePage />} />
      <Route path="/practice-schedule" element={<PracticeSchedulePage />} />
      <Route path="/settings" element={<AccountSettings />} />
      <Route path="/teams" element={<TeamsPage />} />
      <Route path="/tickets" element={<TicketsPage />} />
      <Route path="/reference" element={<ReferencePage />} />
      <Route path="/tryout-review" element={<TryoutReviewPage />} />
      <Route path="/handbook" element={<HandbookPage />} />
      <Route path="/apply" element={<ApplicationPage />} />
      <Route path="*" element={<RouteNotFound />} />
    </Routes>
  );
}

function ballkidRoutes(setToken) {
  return (
    <Routes>
      <Route exact path="/" element={<BallkidHomePage />} />
      <Route path="/list" element={<BallkidList />} />{" "}
      <Route path="/ballkid/:pk" element={<BallkidPage />} />
      <Route path="/feedback" element={<FeedbackPage />} />
      <Route path="/messages" element={<DirectMessagesPage />} />
      <Route path="/notifications" element={<NotificationsPage />} />
      <Route path="/login" element={<LoginPage setToken={setToken} />} />
      <Route path="/me" element={<MyProfile />} />
      <Route path="/schedule" element={<SchedulePage />} />
      <Route path="/practice-schedule" element={<PracticeSchedulePage />} />
      <Route path="/settings" element={<AccountSettings />} />
      <Route path="/teams" element={<TeamsPage />} />
      <Route path="/tickets" element={<TicketsPage />} />
      <Route path="/reference" element={<ReferencePage />} />
      <Route path="/handbook" element={<HandbookPage />} />
      <Route path="/apply" element={<ApplicationPage />} />
      <Route path="*" element={<RouteNotFound />} />
    </Routes>
  );
}

function ticketingRoutes(setToken) {
  return (
    <Routes>
      <Route exact path="/" element={<TicketsPage />} />
      <Route path="/login" element={<LoginPage setToken={setToken} />} />
      <Route path="/tickets" element={<TicketsPage />} />
      <Route path="/reference" element={<ReferencePage />} />
      <Route path="/handbook" element={<HandbookPage />} />
      <Route path="/apply" element={<ApplicationPage />} />
      <Route path="*" element={<RouteNotFound />} />
    </Routes>
  );
}

function loggedOutRoutes(setToken) {
  return (
    <Routes>
      <Route path="/apply" element={<ApplicationPage />} />
      <Route path="/handbook" element={<HandbookPage />} />
      <Route path="/reference" element={<ReferencePage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password/:uid/:token" element={<ResetPassword />} />
      <Route path="/reset-email-sent" element={<ResetEmailSent />} />
      <Route
        path="/reset-password-complete"
        element={<ResetPasswordComplete />}
      />
      <Route path="*" element={<LoginPage setToken={setToken} />} />
    </Routes>
  );
}

export default function HomePage(props) {
  const { token, setToken } = useToken();
  const isMobile = useIsMobile();

  useEffect(() => {
    setUnauthorizedHandler(() => setToken(""));
  }, [setToken]);

  const group = getLocalStorage("group");
  const isSuperuser = getIsSuperuser();

  return !token ? (
    <Router>
      <Navbar isLoggedIn={false} setToken={setToken} />
      {loggedOutRoutes(setToken)}
    </Router>
  ) : (
    <Router>
      <Navbar isLoggedIn={true} setToken={setToken} />
      {group === "chairperson" || isSuperuser
        ? chairpersonRoutes(isMobile, setToken)
        : group === "captain"
        ? captainRoutes(setToken)
        : group === "ticketing"
        ? ticketingRoutes(setToken)
        : ballkidRoutes(setToken)}
    </Router>
  );
}
