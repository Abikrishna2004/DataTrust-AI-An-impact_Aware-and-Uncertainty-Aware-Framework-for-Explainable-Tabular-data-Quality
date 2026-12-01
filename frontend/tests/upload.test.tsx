import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { UploadPage } from "../src/pages/upload/UploadPage";
import { ToastProvider } from "../src/context/ToastContext";
import { api } from "../src/lib/api";

vi.mock("../src/lib/api", () => ({
  api: {
    post: vi.fn(),
  },
}));

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ToastProvider>
      <BrowserRouter>{ui}</BrowserRouter>
    </ToastProvider>
  );
}

describe("Dataset Upload Page Tests", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders upload dropzone, metadata inputs, and submit button", () => {
    renderWithProviders(<UploadPage />);

    expect(screen.getByRole("heading", { name: /upload dataset/i })).toBeInTheDocument();
    expect(screen.getByText(/drag and drop your dataset here/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/dataset name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/application domain/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /ingest & create version 1/i })).toBeInTheDocument();
  });

  it("disables submit button until a file is selected", () => {
    renderWithProviders(<UploadPage />);

    const submitBtn = screen.getByRole("button", { name: /ingest & create version 1/i });
    expect(submitBtn).toBeDisabled();
  });

  it("rejects oversized file exceeding 50MB", async () => {
    renderWithProviders(<UploadPage />);

    // Create a 51MB mock file
    const oversizedFile = new File(["x".repeat(1024)], "huge_data.csv", { type: "text/csv" });
    Object.defineProperty(oversizedFile, "size", { value: 55 * 1024 * 1024 });

    const dropzone = screen.getByText(/drag and drop your dataset here/i).closest("div");
    if (dropzone) {
      fireEvent.drop(dropzone, {
        dataTransfer: {
          files: [oversizedFile],
        },
      });
    }

    await waitFor(() => {
      expect(screen.getByText(/exceeds 50mb limit/i)).toBeInTheDocument();
    });
  });

  it("accepts valid CSV file and populates filename", async () => {
    renderWithProviders(<UploadPage />);

    const validFile = new File(["id,val\n1,10\n"], "patients_cohort.csv", { type: "text/csv" });

    const dropzone = screen.getByText(/drag and drop your dataset here/i).closest("div");
    if (dropzone) {
      fireEvent.drop(dropzone, {
        dataTransfer: {
          files: [validFile],
        },
      });
    }

    await waitFor(() => {
      expect(screen.getByText("patients_cohort.csv")).toBeInTheDocument();
      expect(screen.getByDisplayValue("patients cohort")).toBeInTheDocument();
    });
  });

  it("submits valid dataset upload and handles response", async () => {
    const mockPost = vi.mocked(api.post).mockResolvedValueOnce({
      data: {
        dataset: { id: "ds-123", name: "patients cohort", domain: "healthcare" },
        detected_encoding: "utf-8",
        detected_delimiter: ",",
      },
    });

    renderWithProviders(<UploadPage />);

    const validFile = new File(["id,val\n1,10\n"], "patients_cohort.csv", { type: "text/csv" });
    const dropzone = screen.getByText(/drag and drop your dataset here/i).closest("div");
    if (dropzone) {
      fireEvent.drop(dropzone, {
        dataTransfer: {
          files: [validFile],
        },
      });
    }

    await waitFor(() => {
      expect(screen.getByText("patients_cohort.csv")).toBeInTheDocument();
    });

    const submitBtn = screen.getByRole("button", { name: /ingest & create version 1/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalled();
    });
  });
});
