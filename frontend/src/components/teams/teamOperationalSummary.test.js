import { getTeamOperationalSummary } from "./teamOperationalSummary";

describe("getTeamOperationalSummary", () => {
  it("identifies staffed teams below target and teams without upcoming shifts", () => {
    const assigned = [
      { id: 1, current_team: 1 },
      { id: 2, current_team: 1 },
      ...Array.from({ length: 9 }, (_, index) => ({
        id: index + 3,
        current_team: 2,
      })),
    ];

    expect(
      getTeamOperationalSummary(
        assigned,
        [1, 2, 3],
        [{ team: 1, court: "Court 1", start: 10 }]
      )
    ).toEqual({
      belowTarget: [{ team: 1, count: 2 }],
      withoutUpcomingShift: [2],
    });
  });

  it("does not flag empty teams as staffing or shift gaps", () => {
    expect(getTeamOperationalSummary([], [1, 2], [])).toEqual({
      belowTarget: [],
      withoutUpcomingShift: [],
    });
  });

  it("treats missing data as empty collections", () => {
    expect(getTeamOperationalSummary(null, null, null)).toEqual({
      belowTarget: [],
      withoutUpcomingShift: [],
    });
  });
});
