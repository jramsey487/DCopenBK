import React from "react";
import { render, screen, waitFor, act } from "@testing-library/react";

import { clearApiCache, useApi } from "./api";

function ApiValue() {
  const { data } = useApi("/api/session-data");
  return <div>{data ? data.value : "No session data"}</div>;
}

const response = (value) => ({
  ok: true,
  status: 200,
  text: () => Promise.resolve(JSON.stringify({ value })),
});

beforeEach(() => {
  clearApiCache();
  localStorage.setItem("token", JSON.stringify("session-token"));
  global.fetch = jest.fn();
});

test("clearing session cache removes mounted hook data and reloads for the new session", async () => {
  fetch
    .mockResolvedValueOnce(response("previous account"))
    .mockResolvedValueOnce(response("current account"));

  render(<ApiValue />);

  await waitFor(() => {
    expect(screen.getByText("previous account")).toBeInTheDocument();
  });

  act(() => {
    clearApiCache();
  });

  await waitFor(() => {
    expect(screen.getByText("current account")).toBeInTheDocument();
  });
  expect(fetch).toHaveBeenCalledTimes(2);
});
