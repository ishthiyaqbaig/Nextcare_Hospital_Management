import { Search, Stethoscope, UserRound } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { listAppointmentDoctorsApi } from "@/features/appointments/api";
import type { DoctorProfileItem } from "@/features/appointments/types";

export function PublicDoctorDirectory() {
  const [doctors, setDoctors] = useState<DoctorProfileItem[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(false);
    void listAppointmentDoctorsApi({ available_only: true, page_size: 100 })
      .then(({ items }) => active && setDoctors(items))
      .catch(() => active && setError(true))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  const departments = useMemo(
    () => [...new Set(doctors.map((doctor) => doctor.department_name))],
    [doctors],
  );
  const [department, setDepartment] = useState("");
  const results = doctors.filter((doctor) => {
    const matchesText =
      `${doctor.display_name} ${doctor.specialization_name ?? ""}`
        .toLowerCase()
        .includes(query.toLowerCase());
    return (
      matchesText && (!department || doctor.department_name === department)
    );
  });

  return (
    <section
      id="doctors"
      className="space-y-5"
      aria-labelledby="doctor-directory-heading"
    >
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-2xl space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">
            Care team
          </p>
          <h2
            id="doctor-directory-heading"
            className="text-2xl font-bold tracking-tight text-ink"
          >
            Find a Doctor
          </h2>
          <p className="text-sm text-muted">
            Search active, bookable doctors from the hospital appointment
            system.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="doctor-search">
            Search doctors
          </label>
          <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2">
            <Search className="h-4 w-4 text-muted" aria-hidden="true" />
            <input
              id="doctor-search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search doctors"
              className="w-40 bg-transparent text-sm text-ink outline-none"
            />
          </div>
          <label className="sr-only" htmlFor="doctor-department">
            Department
          </label>
          <select
            id="doctor-department"
            value={department}
            onChange={(event) => setDepartment(event.target.value)}
            className="rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink"
          >
            <option value="">All departments</option>
            {departments.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {loading && (
        <div
          className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3"
          aria-label="Loading doctors"
        >
          {[1, 2, 3].map((key) => (
            <div
              key={key}
              className="h-44 animate-pulse rounded-2xl border border-line bg-surface"
            />
          ))}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-error/30 bg-red-50 p-4 text-sm text-error dark:bg-red-950/20">
          The doctor directory is temporarily unavailable. Please try again
          later or contact the hospital desk.
        </div>
      )}
      {!loading && !error && results.length === 0 && (
        <div className="rounded-xl border border-line bg-surface p-6 text-sm text-muted">
          No matching doctors are currently available for online booking.
        </div>
      )}
      {!loading && !error && results.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {results.map((doctor) => (
            <article
              key={doctor.id}
              className="rounded-2xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-primary/50 hover:shadow-md"
            >
              <div className="flex items-start gap-3">
                <span className="grid h-11 w-11 place-items-center rounded-xl bg-teal-50 text-primary dark:bg-teal-950/50">
                  <UserRound className="h-5 w-5" aria-hidden="true" />
                </span>
                <div>
                  <h3 className="font-semibold text-ink">
                    {doctor.display_name}
                  </h3>
                  <p className="text-xs text-muted">
                    {doctor.specialization_name ?? doctor.department_name}
                  </p>
                </div>
              </div>
              <div className="mt-4 flex items-center gap-2 text-xs text-muted">
                <Stethoscope
                  className="h-4 w-4 text-primary"
                  aria-hidden="true"
                />
                {doctor.department_name}
              </div>
              <Link
                to={`/login/patient?doctor=${encodeURIComponent(doctor.id)}&department=${encodeURIComponent(doctor.department_id)}`}
                className="mt-5 inline-flex w-full justify-center rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-white hover:opacity-90"
              >
                Book appointment
              </Link>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
