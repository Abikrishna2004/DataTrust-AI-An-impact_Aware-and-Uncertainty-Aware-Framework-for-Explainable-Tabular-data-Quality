import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { App } from "../src/App";

describe("App Root Component", () => {
  it("redirects unauthenticated root to Login Page with Data Trust branding", () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: /sign in to data trust/i })).toBeInTheDocument();
    expect(screen.getByText(/impact-aware scientific data quality & audit platform/i)).toBeInTheDocument();
  });
});
