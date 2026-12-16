import { buildCheckinDatasets } from "./CheckinHistoryChart";

const days = [
  new Date(2026, 6, 20),
  new Date(2026, 6, 21),
];

describe("buildCheckinDatasets", () => {
  test("keeps multiple check-in sessions on the same day separate", () => {
    const result = buildCheckinDatasets(
      [
        {
          start: "2026-07-20T08:00:00",
          end: "2026-07-20T12:00:00",
        },
        {
          start: "2026-07-20T14:00:00",
          end: "2026-07-20T18:30:00",
        },
      ],
      days
    );

    expect(result.datasets).toHaveLength(4);
    expect(result.datasets[0].stack).not.toBe(result.datasets[2].stack);
    expect(result.datasets[1].data[0]).toBe(4);
    expect(result.datasets[3].data[0]).toBe(4.5);
  });

  test("plots a session crossing midnight as one continuous segment", () => {
    const result = buildCheckinDatasets(
      [
        {
          start: "2026-07-20T22:00:00",
          end: "2026-07-21T02:00:00",
        },
      ],
      days
    );

    expect(result.datasets[0].data[0]).toBe(22);
    expect(result.datasets[1].data[0]).toBe(4);
    expect(result.maxHour).toBe(30);
  });

  test("plots check-ins that begin after midnight on the 24+ hour scale", () => {
    const result = buildCheckinDatasets(
      [
        {
          start: "2026-07-21T01:30:00",
          end: "2026-07-21T04:00:00",
        },
      ],
      days
    );

    expect(result.datasets[0].data[1]).toBe(25.5);
    expect(result.datasets[1].data[1]).toBe(2.5);
  });

  test("uses the current time for an open check-in with no recorded duration", () => {
    const result = buildCheckinDatasets(
      [{ start: "2026-07-20T10:00:00", end: null, duration: "00:00:00" }],
      days,
      new Date(2026, 6, 20, 12, 30)
    );

    expect(result.datasets[1].data[0]).toBe(2.5);
  });

  test("ignores invalid histories and sessions outside tournament days", () => {
    const result = buildCheckinDatasets(
      [
        { start: "not-a-date", end: "2026-07-20T12:00:00" },
        {
          start: "2026-07-22T10:00:00",
          end: "2026-07-22T11:00:00",
        },
      ],
      days
    );

    expect(result.datasets).toHaveLength(0);
  });
});
