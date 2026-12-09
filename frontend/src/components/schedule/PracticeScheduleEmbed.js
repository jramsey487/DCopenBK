import React from "react";
import "./practice-schedule-embed.css";

const PRACTICE_SCHEDULE_URL =
  "https://practice.tmstennis.com/api/iframe?runId=806&public=2&day=1&sitemode=0";

export default function PracticeScheduleEmbed() {
  return (
    <section className="practice-schedule-section" aria-labelledby="practice-schedule-title">
      <div className="practice-schedule-header">
        <div>
          <h2 id="practice-schedule-title">Practice Schedule</h2>
          <p>
            See which players are practicing and where. This schedule is
            provided directly by the tournament practice-court system.
          </p>
        </div>
        <a
          className="practice-schedule-open-link"
          href={PRACTICE_SCHEDULE_URL}
          target="_blank"
          rel="noopener noreferrer"
        >
          Open in new tab
          <span aria-hidden="true">↗</span>
        </a>
      </div>

      <div className="practice-schedule-frame-wrap">
        <iframe
          className="practice-schedule-frame"
          src={PRACTICE_SCHEDULE_URL}
          title="Tournament practice court schedule"
          loading="lazy"
          referrerPolicy="strict-origin-when-cross-origin"
        />
      </div>
      <p className="practice-schedule-footnote">
        If the schedule does not load here, use “Open in new tab” above.
      </p>
    </section>
  );
}
