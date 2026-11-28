import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AttachmentView, { formatSize } from "./AttachmentView";

const attachment = (mime: string, comment: string | null = null) => ({
  id: 41,
  original_name: "specs.pdf",
  size: 1_258_291,
  mime,
  comment,
});

describe("AttachmentView", () => {
  it("shows a png as an image in a 240 px box that opens in a new tab", () => {
    const { container } = render(<AttachmentView attachment={attachment("image/png")} />);

    const img = screen.getByAltText("specs.pdf");
    const link = img.closest("a") as HTMLAnchorElement;
    expect(img.getAttribute("src")).toBe("/api/v1/attachments/41/file");
    expect(link.getAttribute("href")).toBe("/api/v1/attachments/41/file");
    expect(link.target).toBe("_blank");
    expect(link.rel).toBe("noreferrer");
    expect(container.firstElementChild?.className).toContain("h-[240px]");
    expect(screen.queryByText("Download")).toBeNull();
  });

  it.each(["image/svg+xml", "application/pdf"])(
    "shows %s as a flat box with name, size, comment and a download link",
    (mime) => {
      const { container } = render(
        <AttachmentView attachment={attachment(mime, "latest requirements")} />,
      );

      expect(screen.queryByRole("img")).toBeNull();
      expect(container.textContent).toContain("specs.pdf");
      expect(container.textContent).toContain("1.2 MB");
      expect(screen.getByText("comment: latest requirements")).toBeTruthy();
      const download = screen.getByText("Download") as HTMLAnchorElement;
      expect(download.getAttribute("href")).toBe("/api/v1/attachments/41/file");
      expect(download.hasAttribute("download")).toBe(true);
    },
  );

  it("shows an image comment under the image box", () => {
    render(<AttachmentView attachment={attachment("image/webp", "front view")} />);

    expect(screen.getByText("comment: front view")).toBeTruthy();
  });

  it.each(["image/png", "application/pdf"])(
    "shows no comment line for a null comment on %s",
    (mime) => {
      const { container } = render(<AttachmentView attachment={attachment(mime)} />);

      expect(container.textContent).not.toContain("comment:");
    },
  );

  it("renders a name and comment with markup literally", () => {
    const { container } = render(
      <AttachmentView
        attachment={{ ...attachment("application/pdf", "<b>x</b>"), original_name: "<i>n</i>.pdf" }}
      />,
    );

    expect(container.textContent).toContain("<i>n</i>.pdf");
    expect(container.textContent).toContain("comment: <b>x</b>");
    expect(container.querySelector("b, i")).toBeNull();
  });
});

describe("formatSize", () => {
  it.each([
    [1_258_291, "1.2 MB"],
    [348_160, "340.0 KB"],
    [512, "512 B"],
    [1023, "1023 B"],
    [1024, "1.0 KB"],
  ])("formats %i bytes as %s", (bytes, label) => {
    expect(formatSize(bytes)).toBe(label);
  });
});
