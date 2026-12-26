import { vi } from "vitest";
import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import MobileNavDrawer from "./MobileNavDrawer";

vi.mock("./Utils", () => ({
  getLocalStorage: jest.fn(() => null),
}));

vi.mock("./pushLogout", () => ({
  removeDeviceSubscriptionOnLogout: jest.fn(),
}));

vi.mock("./api", () => ({
  api: jest.fn(),
  clearApiCache: jest.fn(),
}));

test("moves focus into the drawer, traps Tab, and restores focus on Escape", () => {
  render(
    <MemoryRouter>
      <MobileNavDrawer group="ballkid" setToken={jest.fn()} />
    </MemoryRouter>
  );

  const trigger = screen.getByRole("button", { name: "Open menu" });
  trigger.focus();
  fireEvent.click(trigger);

  const closeButton = screen.getByRole("button", { name: "Close", exact: true });
  const logoutButton = screen.getByRole("button", { name: "Log out" });

  expect(closeButton).toHaveFocus();

  // Shift+Tab from the first control wraps to the final control in the drawer.
  fireEvent.keyDown(closeButton, { key: "Tab", shiftKey: true });
  expect(logoutButton).toHaveFocus();

  // Tab from the final control wraps back to the first control.
  fireEvent.keyDown(logoutButton, { key: "Tab" });
  expect(closeButton).toHaveFocus();

  fireEvent.keyDown(closeButton, { key: "Escape" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});
