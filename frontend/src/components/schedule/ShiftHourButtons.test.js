import { vi } from "vitest";
import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { api } from "../api";
import ShiftHourButtons from "./ShiftHourButtons";

vi.mock("../api", () => ({
  api: jest.fn(),
}));

describe("ShiftHourButtons", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test("prevents a second shift request while the first request is pending", async () => {
    let resolveRequest;
    const request = new Promise((resolve) => {
      resolveRequest = resolve;
    });
    api.mockReturnValue(request);
    const setUpdated = jest.fn();

    render(<ShiftHourButtons hour={10} setUpdated={setUpdated} />);

    const upButton = screen.getByRole("button", {
      name: "Shift schedule up by 30 minutes",
    });
    const downButton = screen.getByRole("button", {
      name: "Shift schedule down by 30 minutes",
    });

    fireEvent.click(upButton);

    expect(api).toHaveBeenCalledTimes(1);
    expect(api).toHaveBeenCalledWith("/api/shift-schedule", {
      method: "PATCH",
      body: { direction: "up", hour: 10 },
      invalidates: ["/api/get-schedule"],
    });
    expect(upButton).toBeDisabled();
    expect(downButton).toBeDisabled();
    expect(upButton.parentElement).toHaveAttribute("aria-busy", "true");

    fireEvent.click(downButton);
    expect(api).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolveRequest();
      await request;
    });

    await waitFor(() => expect(upButton).toBeEnabled());
    expect(setUpdated).toHaveBeenCalledTimes(1);
    expect(setUpdated).toHaveBeenCalledWith(true);
    expect(upButton.parentElement).toHaveAttribute("aria-busy", "false");
  });

  test("re-enables both controls after a failed request", async () => {
    api.mockRejectedValue(new Error("Schedule update failed"));
    const setUpdated = jest.fn();
    const alert = jest.spyOn(window, "alert").mockImplementation(() => {});

    render(<ShiftHourButtons hour={11} setUpdated={setUpdated} />);

    const upButton = screen.getByRole("button", {
      name: "Shift schedule up by 30 minutes",
    });
    const downButton = screen.getByRole("button", {
      name: "Shift schedule down by 30 minutes",
    });

    fireEvent.click(downButton);

    await waitFor(() => expect(downButton).toBeEnabled());
    expect(upButton).toBeEnabled();
    expect(alert).toHaveBeenCalledWith("Schedule update failed");
    expect(setUpdated).not.toHaveBeenCalled();

    alert.mockRestore();
  });
});
