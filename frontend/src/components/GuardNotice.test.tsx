import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { GuardInfo } from "@/lib/types";
import GuardNotice from "./GuardNotice";

function makeGuard(overrides: Partial<GuardInfo> = {}): GuardInfo {
  return {
    passed: true,
    blocks_result: false,
    findings: [],
    top_margin: 0.8,
    margin_warning: false,
    relabelled: false,
    ...overrides,
  };
}

describe("GuardNotice", () => {
  it("tidak menampilkan apa pun bila guard lolos sepenuhnya", () => {
    const { container } = render(<GuardNotice guard={makeGuard()} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("menampilkan peringatan 'belum tervalidasi' beserta saran foto ulang", () => {
    render(
      <GuardNotice
        guard={makeGuard({
          passed: false,
          findings: [
            {
              code: "shape_not_round",
              message: "Bentuk objek tidak menyerupai tomat.",
              hints: ["Gunakan satu tomat saja."],
              metric: "circularity",
              value: 0.12,
              threshold: 0.2,
            },
          ],
        })}
      />
    );

    expect(screen.getByText(/belum tervalidasi/i)).toBeInTheDocument();
    expect(screen.getByText(/Bentuk objek tidak menyerupai tomat/)).toBeInTheDocument();
    expect(screen.getByText("Gunakan satu tomat saja.")).toBeInTheDocument();
    expect(screen.getByText(/ambang 0.20/)).toBeInTheDocument();
  });

  it("menampilkan peringatan margin tipis dalam poin persen", () => {
    render(<GuardNotice guard={makeGuard({ top_margin: 0.09, margin_warning: true })} />);

    expect(screen.getByText(/berdekatan/)).toBeInTheDocument();
    expect(screen.getByText("9.0 poin persen")).toBeInTheDocument();
  });

  it("menjelaskan label yang diturunkan ke bukan tomat", () => {
    render(
      <GuardNotice
        guard={makeGuard({
          passed: false,
          relabelled: true,
          findings: [{ code: "shape_aspect", message: "Proporsi tidak wajar.", hints: [] }],
        })}
      />
    );

    expect(screen.getByText(/Label diturunkan/i)).toBeInTheDocument();
    expect(screen.getByText(/diturunkan menjadi .bukan tomat./)).toBeInTheDocument();
  });

  it("menghindari saran yang duplikat antar temuan", () => {
    const hint = "Gunakan satu tomat saja.";
    render(
      <GuardNotice
        guard={makeGuard({
          passed: false,
          findings: [
            { code: "a", message: "A", hints: [hint] },
            { code: "b", message: "B", hints: [hint] },
          ],
        })}
      />
    );

    expect(screen.getAllByText(hint)).toHaveLength(1);
  });
});
