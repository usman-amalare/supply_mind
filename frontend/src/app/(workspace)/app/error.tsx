"use client";
export default function Failure({ reset }: { reset: () => void }) { return <div role="alert" className="card"><p>This screen could not load.</p><button className="btn mt-3" onClick={reset}>Try again</button></div>; }
