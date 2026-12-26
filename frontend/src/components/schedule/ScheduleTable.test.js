import { vi } from "vitest";
import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { api } from "../api";
import { ScheduleTable } from "./ScheduleTable";

vi.mock("../api", () => ({
  api: jest.fn(),
}));

vi.mock("../Utils", () => ({
  isCurrentScheduleSlot: () => false,
  isHalfHourSlot: () => false,
  dayHourToStr: (hour) => String(hour),
  ConfirmDialog: () => null,
}));

const shifts = [{ start: 10, court: "Court 1", team: 12 }];

describe("ScheduleTable team assignments", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    api.mockResolvedValue({});
  });

  test("saves once on blur rather than on every keystroke", async () => {
    const setUpdated = jest.fn();
    render(
      <ScheduleTable shifts={shifts} date="2026-07-20" setUpdated={setUpdated} />
    );
    const input = screen.getByRole("textbox", {
      name: "Team for Court 1 at this time",
    });
    fireEvent.change(input, { target: { value: "123" } });
    expect(api).not.toHaveBeenCalled();
    fireEvent.blur(input);
    await waitFor(() => expect(api).toHaveBeenCalledTimes(1));
    expect(api).toHaveBeenCalledWith("/api/update-schedule", {
      method: "PATCH",
      body: { hour: 10, court: "Court 1", team: "123" },
      invalidates: ["/api/get-schedule"],
    });
    await waitFor(() => expect(setUpdated).toHaveBeenCalledWith(true));
  });

  test("does not save an unchanged team assignment", () => {
    const setUpdated = jest.fn();
    render(
      <ScheduleTable shifts={shifts} date="2026-07-20" setUpdated={setUpdated} />
    );
    fireEvent.blur(
      screen.getByRole("textbox", {
        name: "Team for Court 1 at this time",
      })
    );
    expect(api).not.toHaveBeenCalled();
    expect(setUpdated).not.toHaveBeenCalled();
  });

  test("pressing Enter commits the edited team assignment", async () => {
    render(
      <ScheduleTable shifts={shifts} date="2026-07-20" setUpdated={jest.fn()} />
    );
    const input = screen.getByRole("textbox", {
      name: "Team for Court 1 at this time",
    });
    input.focus();
    fireEvent.change(input, { target: { value: "24" } });
    fireEvent.keyDown(input, { key: "Enter" });
    await waitFor(() => expect(api).toHaveBeenCalledTimes(1));
    expect(api).toHaveBeenCalledWith(
      "/api/update-schedule",
      expect.objectContaining({
        body: { hour: 10, court: "Court 1", team: "24" },
      })
    );
  });

  test("keeps the edited value and displays an error when saving fails", async () => {
    api.mockRejectedValueOnce(new Error("Schedule update failed"));
    render(
      <ScheduleTable shifts={shifts} date="2026-07-20" setUpdated={jest.fn()} />
    );
    const input = screen.getByRole("textbox", {
      name: "Team for Court 1 at this time",
    });
    fireEvent.change(input, { target: { value: "99" } });
    fireEvent.blur(input);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Schedule update failed"
    );
    expect(input).toHaveValue("99");
    expect(input).toHaveAttribute("aria-invalid", "true");
  });
});
