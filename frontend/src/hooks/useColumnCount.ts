import { useEffect, useState } from "react";

export function columnCountForWidth(width: number): number {
  if (width < 640) return 2;
  if (width < 1024) return 3;
  if (width < 1536) return 4;
  return 5;
}

export function useColumnCount(): number {
  const [count, setCount] = useState(() => columnCountForWidth(window.innerWidth));
  useEffect(() => {
    const update = () => setCount(columnCountForWidth(window.innerWidth));
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  return count;
}