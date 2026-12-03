import type { V4PortalMeta } from "./portals";

function renderIconShape(portal: V4PortalMeta) {
  switch (portal.index) {
    case 0:
      return (
        <>
          <path d="M110 48 145 62v31q0 25-35 42-35-17-35-42V62Z" />
          <path d="m94 90 12 12 22-24" />
        </>
      );
    case 1:
      return <path d="M68 52v75h88M83 112V91m25 21V75m25 37V59" />;
    case 3:
      return (
        <>
          <path d="M75 50v27a22 22 0 0 0 44 0V50M75 50h-8m52 0h8M97 99v13a18 18 0 0 0 36 0v-8" />
          <circle cx="133" cy="96" r="8" />
        </>
      );
    case 4:
      return <path d="M61 94h20l10-22 16 44 14-31 9 9h30" />;
    case 5:
      return (
        <>
          <path d="M110 116 73 80C52 54 88 39 110 65c22-26 58-11 37 15Z" />
          <path d="M110 75v23m-11-12h22" />
        </>
      );
    case 6:
      return <path d="M58 58v65m104-40v40M58 104h104M58 83h90q14 0 14 14v7M78 83V68h26v15" />;
    case 10:
      return (
        <>
          <path d="M92 48h36m-30 0v30l-26 40q-5 12 8 12h60q13 0 8-12l-26-40V48M87 105h46" />
          <circle cx="109" cy="116" r="3" />
        </>
      );
    case 13:
      return (
        <>
          <rect x="75" y="65" width="70" height="45" rx="22" transform="rotate(-35 110 87)" />
          <path d="m97 69 26 37" />
        </>
      );
    case 14:
      return (
        <>
          <rect x="79" y="49" width="62" height="85" rx="7" />
          <path d="M92 70h36M92 85h36M92 100h22" />
        </>
      );
    case 22:
      return (
        <>
          <circle cx="110" cy="68" r="18" />
          <path d="M73 128v-9q0-25 37-25t37 25v9" />
        </>
      );
    default:
      return (
        <text x="110" y="110" textAnchor="middle" fontSize="60" fill="white" stroke="none">
          {portal.symbol}
        </text>
      );
  }
}

export function PortalArt({ portal }: { portal: V4PortalMeta }) {
  return (
    <svg
      className="hidden sm:block w-44 md:w-56 shrink-0 overflow-visible drop-shadow-lg"
      viewBox="0 0 220 180"
      aria-hidden="true"
    >
      <circle cx="110" cy="90" r="78" fill="#ffffff0d" stroke="#ffffff40" />
      <g className="v4-orbit">
        <circle
          cx="110"
          cy="90"
          r="87"
          fill="none"
          stroke="#ffffff55"
          strokeDasharray="3 9"
        />
        <circle cx="110" cy="3" r="5" fill="#b9f7ee" />
        <circle cx="110" cy="177" r="3" fill="white" />
      </g>
      <g className="v4-float">
        <rect
          x="47"
          y="28"
          width="126"
          height="124"
          rx="26"
          fill="#ffffff18"
          stroke="#ffffff70"
        />
        <g
          fill="none"
          stroke="white"
          strokeWidth="4"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          {renderIconShape(portal)}
        </g>
      </g>
      <path
        className="v4-trace"
        d="M8 155h42l9-12 10 23 11-11h132"
        stroke="#b9f7ee"
        strokeWidth="2"
        fill="none"
      />
    </svg>
  );
}
