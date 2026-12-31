from django.urls import path

from api.views.ballkid import *
from api.views.schedule import *
from api.views.rating import *
from api.views.shared_feedback import ShareRatingFeedback, MySharedFeedback
from api.views.debug import *
from api.views.tickets import *
from api.views.application import *
from api.views.shift_group import *
from api.views.database_query import *
from api.views.sizing_report import *
from api.views.live_scores import *
from api.views.captain_rating import *
from api.views.trivia import *
from api.views.captain_trivia import CaptainTeamTrivia
from api.views.notifications import *
from api.views.notification_feed import NotificationFeedView
from api.views.action_log import *
from api.views.season_rollover import *
from api.views.daily_crew_briefing import DailyCrewBriefingView
from api.views.morning_meeting import MorningMeetingView
from api.views.self_checkout import UpdateMyCheckoutTime
from api.views.wed_thu_roster import WedThuRosterView, MyWedThuAvailabilityView
from api.views.post_tourney import PostTourneyView
from api.views.messaging import (MessagingStatusView, MessagingPeopleView, MessagingConversationListView, MessagingConversationMessagesView)


# Ballkid URLs
ballkid_urls = [
    path("list", BallkidsList.as_view(), name="list"),
    path("list/<int:pk>", BallkidsList.as_view(), name="list-ratings"),
    path("emails-list", EmailsList.as_view(), name="emails-list"),
    path("sorted-list", BallkidsSortedList.as_view(), name="sorted-list"),
    path("sorted-list/<int:pk>", BallkidsSortedList.as_view(), name="sorted-list-ratings"),
    path("inactive-list", BallkidsInactiveList.as_view(), name="inactive-list"),
    path("self-cut-list", SelfCutList.as_view(), name="self-cut-list"),
    path("create-ballkid", CreateBallkid.as_view(), name="create-ballkid"),
    path("get-ballkid/<int:pk>", GetBallkid.as_view(), name="get-ballkid"),
    path("get-ballkid/<int:pk>/<int:me>", GetBallkid.as_view(), name="get-ballkid-ratings"),
    path("update-ballkid", UpdateBallkid.as_view(), name="update-ballkid"),
    path("update-my-checkout-time", UpdateMyCheckoutTime.as_view(), name="update-my-checkout-time"),
    path("wed-thu-roster", WedThuRosterView.as_view(), name="wed-thu-roster"),
    path("wed-thu-roster/<int:pk>", WedThuRosterView.as_view(), name="wed-thu-roster-item"),
    path("my-wed-thu-availability", MyWedThuAvailabilityView.as_view(), name="my-wed-thu-availability"),
    path("reorder-ballkids", ReorderBallkids.as_view(), name="reorder-ballkids"),
    path("checkout-all", CheckoutAll.as_view(), name="checkout-all"),
    path("cut-all", CutAll.as_view(), name="cut-all"),
    path("archive-all", ArchiveAll.as_view(), name="archive-all"),
]

teams_urls = [
    path("calc-num-teams", CalcNumTeams.as_view(), name="calc-num-teams"),
    path("clear-team", ClearTeam.as_view(), name="clear-team"),
    path("create-teams", CreateTeams.as_view(), name="create-teams"),
    path("team-pairs", TeamPairs.as_view(), name="team-pairs"),
    path("get-past-finals/<int:year>", GetPastFinals.as_view(), name="get-past-finals"),
]

schedule_urls = [
    path("get-schedule", GetSchedule.as_view(), name="get-schedule"),
    path("delete-schedule", DeleteSchedule.as_view(), name="delete-schedule"),
    path("create-schedule", CreateSchedule.as_view(), name="create-schedule"),
    path("shift-schedule", ShiftSchedule.as_view(), name="shift-schedule"),
    path("update-schedule", UpdateSchedule.as_view(), name="update-schedule"),
    path("add-hour", AddDeleteHour.as_view(), name="add-hour"),
    path("delete-hour", AddDeleteHour.as_view(), name="add-hour-delete"),
    path("add-court", AddCourt.as_view(), name="add-court"),
    path("update-court-name", UpdateCourtName.as_view(), name="update-court-name"),
    path("end-court", EndCourt.as_view(), name="end-court"),
    path("update-shift", UpdateShift.as_view(), name="update-shift"),
    path("get-next-shifts", GetNextShifts.as_view(), name="get-next-shifts"),
    path("court-notes", CourtNotes.as_view(), name="court-notes"),
]

notification_urls = [
    path("notification-settings", NotificationSettingsView.as_view(), name="notification-settings"),
    path("notification-subscribe", NotificationSubscribeView.as_view(), name="notification-subscribe"),
    path("push-announcement", PushAnnouncementView.as_view(), name="push-announcement"),
    path("notification-feed", NotificationFeedView.as_view(), name="notification-feed"),
]

live_score_urls = [
    path("live-scores", LiveScores.as_view(), name="live-scores"),
]

analytics_urls = [
    path("get-average-checkin-leaderboard", GetAverageCheckinLeaderboard.as_view(), name="get-average-checkin-leaderboard"),
    path("get-average-checkin-time/<int:pk>", GetAverageCheckinTime.as_view(), name="get-average-checkin-time"),
    path("get-average-court-leaderboard", GetAverageCourtLeaderboard.as_view(), name="get-average-court-leaderboard"),
    path("get-ballkid-leaderboard", GetRatingsBallkidLeaderboard.as_view(), name="get-ballkid-leaderboard"),
    path("get-captains/<int:pk>", GetCaptainAnalytics.as_view(), name="get-captains"),
    path("get-captain-leaderboard", GetRatingsCaptainLeaderboard.as_view(), name="get-captain-leaderboard"),
    path("get-checkins/<int:pk>", GetCheckinHistory.as_view(), name="get-checkins"),
    path("get-checkin-court-analytics/<int:pk>", GetCheckinCourtAnalytics.as_view(), name="get-checkin-court-analytics"),
    path("get-checkin-leaderboard", GetCheckinLeaderboard.as_view(), name="get-checkin-leaderboard"),
    path("get-court-leaderboard", GetCourtLeaderboard.as_view(), name="get-court-leaderboard"),
    path("get-cut-history/<int:pk>", GetCutHistory.as_view(), name="get-cut-history"),
    path("get-finals-history/<int:pk>", GetFinalsHistory.as_view(), name="get-finals-history"),
    path("get-finals-analytics/<int:pk>", GetFinalsAnalytics.as_view(), name="get-finals-analytics"),
    path("get-past-teams/<int:pk>", GetPastTeams.as_view(), name="get-past-teams"),
]

tournament_urls = [
    path("get-tournament", GetTournament.as_view(), name="get-tournament"),
    path("download", DownloadData.as_view(), name="download"),
    path("banner-list", BannerList.as_view(), name="banner-list"),
    path("update-banner", UpdateBanner.as_view(), name="update-banner"),
    path("reset-data", ResetData.as_view(), name="reset-data"),
    path("ticket-list", TicketList.as_view(), name="ticket-list"),
    path("update-ticket", UpdateTicket.as_view(), name="update-ticket"),
    path("ticket-session", TicketSessionView.as_view(), name="ticket-session"),
    path("request-tickets", RequestTickets.as_view(), name="request-tickets"),
    path("confirm-tickets", ConfirmTickets.as_view(), name="confirm-tickets"),
    path("allocate-tickets", AllocateTickets.as_view(), name="allocate-tickets"),
    path("run-ticket-lottery", RunTicketLottery.as_view(), name="run-ticket-lottery"),
    path("run-ticket-waitlist", RunTicketWaitlist.as_view(), name="run-ticket-waitlist"),
    path("ticket-used", UpdateTicketUsed.as_view(), name="ticket-used"),
]

rating_urls = [
    path("create-rating", CreateRating.as_view(), name="create-rating"),
    path("share-rating-feedback", ShareRatingFeedback.as_view(), name="share-rating-feedback"),
    path("my-feedback", MySharedFeedback.as_view(), name="my-feedback"),
    path("save-draft-rating", SaveDraftRating.as_view(), name="save-draft-rating"),
    path("exclude-rating/<int:pk>", ExcludeRating.as_view(), name="exclude-rating"),
    path("delete-rating/<int:pk>", DeleteRating.as_view(), name="delete-rating"),
    path("get-draft-rating/<int:pk>/<int:ballkid>", GetDraftRating.as_view(), name="get-draft-rating"),
    path("ratings/<int:year>", RatingsList.as_view(), name="ratings"),
    path("calibrated-ratings/<int:year>", CalibratedRatings.as_view(), name="calibrated-ratings"),
    path("my-ratings/<int:pk>", MyRatings.as_view(), name="my-ratings"),
    path("calibration-parameters/<int:pk>", GetCalibrationParamsBallkid.as_view(), name="calibration-parameters-ballkid"),
    path("calibration-parameters", GetCalibrationParams.as_view(), name="calibration-parameters"),
    path("average-calibration-parameters", GetAverageCalibrationParams.as_view(), name="average-calibration-parameters"),
]

captain_rating_urls = [
    path("create-captain-rating", CreateCaptainRating.as_view(), name="create-captain-rating"),
    path("my-captain-ratings", MyCaptainRatings.as_view(), name="my-captain-ratings"),
    path("delete-captain-rating/<int:pk>", DeleteMyCaptainRating.as_view(), name="delete-captain-rating"),
    path("captain-ratings/<int:year>", CaptainRatingsList.as_view(), name="captain-ratings"),
    path("captain-ratings-summary/<int:year>", CaptainRatingsSummary.as_view(), name="captain-ratings-summary"),
    path("captain-feedback-emails/<int:year>", CaptainFeedbackEmails.as_view(), name="captain-feedback-emails"),
]

debug_urls = [
    path("create-checkin-history", CreateCheckinHistory.as_view(), name="create-checkin-history"),
    path("create-team-history", CreateTeamHistory.as_view(), name="create-team-history"),
    path("create-captain-history", CreateCaptainHistory.as_view(), name="create-captain-history"),
    path("create-finals-history", CreateFinalsHistory.as_view(), name="create-finals-history"),
    path("create-cut-history", CreateCutHistory.as_view(), name="create-cut-history"),
    path("bulk-create-users", BulkCreateUsers.as_view(), name="bulk-create-users"),
    path("bulk-create-ballkids", BulkCreateBallkids.as_view(), name="bulk-create-ballkids"),
    path("bulk-create-signups", BulkCreateSignups.as_view(), name="bulk-create-signups"),
    path("bulk-create-ratings", BulkCreateRatings.as_view(), name="bulk-create-ratings"),
    path("bulk-create-finals", BulkCreateFinals.as_view(), name="bulk-create-finals"),
    path("bulk-create-cuts", BulkCreateCuts.as_view(), name="bulk-create-cuts"),
    path("bulk-create-checkins", BulkCreateCheckins.as_view(), name="bulk-create-checkins"),
    path("bulk-checkin", BulkCheckin.as_view(), name="bulk-checkin"),
]

application_urls = [
    path("application-settings", ApplicationSettingsView.as_view(), name="application-settings"),
    path("submit-application", SubmitApplicationView.as_view(), name="submit-application"),
    path("application-edit/<uuid:token>", ApplicationEditView.as_view(), name="application-edit"),
    path("applications", ApplicationListView.as_view(), name="applications"),
    path("applications/veterancy-roster", ApplicationVeterancyRosterView.as_view(), name="applications-veterancy-roster"),
    path("applications/launch-tournament", ApplicationLaunchTournamentView.as_view(), name="applications-launch-tournament"),
    path("applications/launch-preview", ApplicationLaunchPreviewView.as_view(), name="applications-launch-preview"),
    path("applications/launch-send", ApplicationLaunchSendView.as_view(), name="applications-launch-send"),
    path("applications/launch-test-email", ApplicationLaunchTestEmailView.as_view(), name="applications-launch-test-email"),
    path("applications/veterancy-roster/<int:ballkid_id>/decision", ApplicationLaunchDecisionView.as_view(), name="applications-veterancy-roster-decision"),
    # Fixed-name routes must come before the <int:pk> ones (they can't clash
    # with an int, but keeping them together makes the list easy to scan).
    path("applications/export", ApplicationExportView.as_view(), name="applications-export"),
    path("applications/tryout-reminders", TryoutRemindersView.as_view(), name="tryout-reminders"),
    path("applications/waitlist-promote", PromoteFromWaitlistView.as_view(), name="waitlist-promote"),
    path("applications/<int:pk>", ApplicationDetailView.as_view(), name="application-detail"),
    path("applications/<int:pk>/status", UpdateApplicationStatusView.as_view(), name="update-application-status"),
    path("promote-application/<int:pk>", PromoteApplicationView.as_view(), name="promote-application"),
    path("tryout-reviews", TryoutReviewCreateView.as_view(), name="tryout-reviews"),
    path("tryout-reviews/application/<int:application_id>", TryoutReviewListView.as_view(), name="tryout-reviews-application"),
    path("purge-unpromoted-applications", PurgeUnpromotedApplicationsView.as_view(), name="purge-unpromoted-applications"),
    path("applications/<int:pk>/headshot-preview", ApplicationHeadshotPreviewView.as_view(), name="application-headshot-preview"),
    path("applications/<int:pk>/apply-headshot-update", ApplyHeadshotUpdateView.as_view(), name="apply-headshot-update"),
    path("application-interest", ApplicationInterestSignupView.as_view(), name="application-interest"),
    path("application-interest/summary", ApplicationInterestSummaryView.as_view(), name="application-interest-summary"),
    path("application-interest/entries", ApplicationInterestEntriesView.as_view(), name="application-interest-entries"),
    path("application-interest/import", ApplicationInterestImportView.as_view(), name="application-interest-import"),
    path("application-interest/notify", ApplicationInterestNotifyView.as_view(), name="application-interest-notify"),
]

shift_group_urls = [
    path("shift-groups", ShiftGroupListCreateView.as_view(), name="shift-groups"),
    path("shift-groups/<int:pk>", ShiftGroupDetailView.as_view(), name="shift-group-detail"),
]

database_query_urls = [
    path("database-query", DatabaseQueryView.as_view(), name="database-query"),
]

sizing_report_urls = [
    path("sizing-report", SizingReportView.as_view(), name="sizing-report"),
]

trivia_urls = [
    path("captain-team-trivia", CaptainTeamTrivia.as_view(), name="captain-team-trivia"),
    path("trivia", TriviaOptions.as_view(), name="trivia"),
    path("trivia-used", TriviaUsed.as_view(), name="trivia-used"),
]

season_urls = [
    path("action-log", ActionLogList.as_view(), name="action-log"),
    path("season-rollover", SeasonRolloverStatus.as_view(), name="season-rollover"),
]

urlpatterns = (
    ballkid_urls
    + teams_urls
    + schedule_urls
    + notification_urls
    + live_score_urls
    + analytics_urls
    + tournament_urls
    + rating_urls
    + captain_rating_urls
    + debug_urls
    + application_urls
    + shift_group_urls
    + database_query_urls
    + sizing_report_urls
    + trivia_urls
    + season_urls
    + [
        path("daily-crew-briefing", DailyCrewBriefingView.as_view(), name="daily-crew-briefing"),
        path("morning-meeting", MorningMeetingView.as_view(), name="morning-meeting"),
        path("post-tourney", PostTourneyView.as_view(), name="post-tourney"),
        path("messaging/status", MessagingStatusView.as_view(), name="messaging-status"),
        path("messaging/people", MessagingPeopleView.as_view(), name="messaging-people"),
        path("messaging/conversations", MessagingConversationListView.as_view(), name="messaging-conversations"),
        path("messaging/conversations/<int:conversation_id>/messages", MessagingConversationMessagesView.as_view(), name="messaging-conversation-messages"),
    ]
)
