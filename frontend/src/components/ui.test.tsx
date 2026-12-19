import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { Badge, EmptyState, SeverityBadge, StatCard } from "./ui";

describe("UI primitives", () => {
  it("renders a badge with its content", () => {
    render(<Badge tone="success">LOCKED</Badge>);
    expect(screen.getByText("LOCKED")).toBeInTheDocument();
  });

  it("renders severity badges", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByText("critical")).toBeInTheDocument();
  });

  it("renders stat cards", () => {
    render(<StatCard label="Vehicles" value={3} hint="3 online" />);
    expect(screen.getByText("Vehicles")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("3 online")).toBeInTheDocument();
  });

  it("renders empty states", () => {
    render(<EmptyState title="Nothing here" description="Add some data" />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
    expect(screen.getByText("Add some data")).toBeInTheDocument();
  });
});
