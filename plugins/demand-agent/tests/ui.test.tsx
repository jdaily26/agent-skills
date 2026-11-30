import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { App } from "../web/src/main";

describe("Demand Inbox widget", () => {
  beforeEach(() => { window.openai = undefined; });
  it("renders valid structured fixture results and labels them as demo", () => {
    render(<App />);
    expect(screen.getByText("3 opportunities")).toBeInTheDocument();
    expect(screen.getByText("Demo data")).toBeInTheDocument();
    expect(screen.getByText(/Leaving Mailchimp/)).toBeInTheDocument();
  });
});
