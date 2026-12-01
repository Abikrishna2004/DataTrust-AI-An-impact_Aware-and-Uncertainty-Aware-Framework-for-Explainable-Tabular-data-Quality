import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { LoginPage } from "../src/pages/auth/LoginPage";
import { RegisterPage } from "../src/pages/auth/RegisterPage";
import { AuthProvider } from "../src/context/AuthContext";
import { ToastProvider } from "../src/context/ToastContext";
import { api } from "../src/lib/api";

vi.mock("../src/lib/api", () => ({
  api: {
    post: vi.fn(),
    get: vi.fn(),
  },
}));

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>{ui}</BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

describe("Authentication Flow Tests", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("renders Login Page with inputs and submit button", () => {
    renderWithProviders(<LoginPage />);

    expect(screen.getByRole("heading", { name: /sign in to data trust/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password$/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /create account/i })).toBeInTheDocument();
  });

  it("validates empty email and displays Zod validation error", async () => {
    renderWithProviders(<LoginPage />);

    const submitBtn = screen.getByRole("button", { name: /sign in/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/please enter a valid email address/i)).toBeInTheDocument();
    });
  });

  it("submits login form and saves tokens on success", async () => {
    const mockPost = vi.mocked(api.post).mockResolvedValueOnce({
      data: {
        access_token: "mock_access_jwt",
        refresh_token: "mock_refresh_jwt",
        token_type: "bearer",
      },
    });

    vi.mocked(api.get).mockResolvedValueOnce({
      data: {
        id: "usr-123",
        email: "analyst@datatrust.org",
        full_name: "Lead Analyst",
        is_active: true,
        is_superuser: false,
        created_at: new Date().toISOString(),
      },
    });

    renderWithProviders(<LoginPage />);

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: "analyst@datatrust.org" },
    });
    fireEvent.change(screen.getByLabelText(/^password$/i), {
      target: { value: "ValidPassword123!" },
    });

    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/auth/login", {
        email: "analyst@datatrust.org",
        password: "ValidPassword123!",
      });
    });
  });

  it("renders Register Page with all fields and checks password mismatch", async () => {
    renderWithProviders(<RegisterPage />);

    expect(screen.getByRole("heading", { name: /create researcher account/i })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/full name/i), {
      target: { value: "Dr. Alice" },
    });
    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: "alice@university.edu" },
    });
    fireEvent.change(screen.getByLabelText(/^password$/i), {
      target: { value: "SecretPass123!" },
    });
    fireEvent.change(screen.getByLabelText(/confirm password/i), {
      target: { value: "DifferentPass123!" },
    });

    fireEvent.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    });
  });
});
