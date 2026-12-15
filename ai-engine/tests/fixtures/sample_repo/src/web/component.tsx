import React from "react";

interface AppointmentCardProps {
  title: string;
}

export function AppointmentCard({ title }: AppointmentCardProps) {
  return <div className="appointment-card">{title}</div>;
}
