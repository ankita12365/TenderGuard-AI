import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import RiskBadge from "@/components/RiskBadge";
import { buildLocalExplanation } from "@/services/api";
import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import Login from "@/pages/Login";
import Landing from "@/pages/Landing";

describe("RiskBadge", () => {
  it("renders risk tier label and percentage score", () => {
    render(<RiskBadge level="critical" score={0.86} showScore />);
    expect(screen.getByText(/Critical/i)).toBeTruthy();
    expect(screen.getByText(/86/)).toBeTruthy();
  });

  it("renders low risk tier cleanly", () => {
    render(<RiskBadge level="low" score={0.12} showScore />);
    expect(screen.getByText(/Low/i)).toBeTruthy();
  });
});

describe("buildLocalExplanation", () => {
  it("builds ranked 7-factor breakdown and non-accusatory summary", () => {
    const res = buildLocalExplanation({
      id: 1,
      tender_id: 42,
      risk_score: 0.78,
      risk_category: "critical",
      model_version: "v3.1-calibrated-leakage-free",
      explanation_json: {
        composite_score: 78,
        risk_category: "critical",
        sub_scores: {
          price_anomaly: 30,
          repeated_winner: 85,
          vendor_relation: 70,
          bid_rotation: 20,
          cover_bidding: 45,
          complementary_bidding: 10,
          collusion_emergence: 60,
        },
        weights: {
          price_anomaly: 0.2,
          repeated_winner: 0.18,
          vendor_relation: 0.18,
          bid_rotation: 0.14,
          cover_bidding: 0.12,
          complementary_bidding: 0.1,
          collusion_emergence: 0.08,
        },
      },
    } as any);

    expect(res).not.toBeNull();
    expect(res!.factor_breakdown.length).toBe(7);
    expect(res!.factor_breakdown[0].is_primary).toBe(true);
    expect(res!.factor_breakdown[0].factor).toBe("repeated_winner");
    expect(res!.summary_sentence.toLowerCase()).toContain("human review recommended");
  });
});

describe("Unified Login & Landing Intro", () => {
  it("renders unified single-user login without college/prototype footer or dual roles", () => {
    render(
      <MemoryRouter>
        <ThemeProvider>
          <AuthProvider>
            <Login />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );
    expect(screen.getByText(/Click to fill demo login/i)).toBeTruthy();
    expect(screen.getByText(/user@tenderguard\.gov/i)).toBeTruthy();
    expect(screen.queryByText(/College Project/i)).toBeNull();
    expect(screen.queryByText(/Mid-Semester Prototype/i)).toBeNull();
  });

  it("renders intro Landing page with Launch Demo CTA", () => {
    render(
      <MemoryRouter>
        <ThemeProvider>
          <AuthProvider>
            <Landing />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );
    expect(screen.getAllByText(/TenderGuard AI/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Launch Demo/i)).toBeTruthy();
    expect(screen.queryByText(/Mid-Semester Prototype/i)).toBeNull();
  });
});
