import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "@/api/client";
import type { UploadJob } from "@/api/types";
import { UploadTile } from "@/components/UploadTile";

const job = (state: UploadJob["state"], extra: Partial<UploadJob> = {}): UploadJob => ({
  job_id: "upload-0123456789ab", state, progress: 0.5, message: "Indexing on Modal", video: null, ...extra,
});

const choose = (container: HTMLElement) =>
  fireEvent.change(container.querySelector("input[type=file]")!, { target: { files: [new File(["x"], "clip.mp4")] } });

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("UploadTile", () => {
  it("explains that upload is off and offers no file input", () => {
    const { container } = render(<UploadTile mode="off" onReady={() => {}} />);
    expect(screen.getByText("Upload is turned off for this session.")).toBeTruthy();
    expect(container.querySelector("input")).toBeNull();
  });

  it("shows progress and selects the video when it is ready", async () => {
    vi.spyOn(api, "createUpload").mockResolvedValue(job("queued"));
    const get = vi.spyOn(api, "getUpload")
      .mockResolvedValueOnce(job("running"))
      .mockRejectedValueOnce(new ApiError("offline", "offline", true, 0))
      .mockResolvedValue(job("ready", { video: { id: "upload-0123456789ab", title: "clip" } as UploadJob["video"] }));
    const onReady = vi.fn();
    const { container } = render(<UploadTile mode="modal" onReady={onReady} pollMs={5} />);
    choose(container);
    await screen.findByText("Indexing on Modal");
    await waitFor(() => expect(onReady).toHaveBeenCalledWith("upload-0123456789ab"));
    expect(screen.getByText("clip is ready and selected.")).toBeTruthy();
    expect(get).toHaveBeenCalledTimes(3);
  });

  it("shows why a job failed", async () => {
    vi.spyOn(api, "createUpload").mockResolvedValue(job("queued"));
    vi.spyOn(api, "getUpload").mockResolvedValue(job("failed", { message: "This file could not be read as a video." }));
    const { container } = render(<UploadTile mode="local" onReady={() => {}} pollMs={5} />);
    choose(container);
    expect((await screen.findByRole("alert")).textContent).toBe("This file could not be read as a video.");
  });

  it("shows why an upload was refused", async () => {
    vi.spyOn(api, "createUpload").mockRejectedValue(new ApiError("upload_busy", "Another upload is still being indexed.", true, 409));
    const { container } = render(<UploadTile mode="modal" onReady={() => {}} />);
    choose(container);
    expect((await screen.findByRole("alert")).textContent).toBe("Another upload is still being indexed.");
  });
});
