// Dark or light, for every page. The choice lives on <html data-theme>, and index.css
// holds both sets of colours. Dark is the default. index.html repeats the read below
// before the first paint, so a light-theme reload does not flash dark.
import { useCallback, useState } from "react";

export type Theme = "dark" | "light";
const KEY = "screener-theme";

function stored(): Theme {
  try {
    return localStorage.getItem(KEY) === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(stored);
  const toggle = useCallback(() => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    if (next === "light") document.documentElement.dataset.theme = "light";
    else delete document.documentElement.dataset.theme;
    try {
      localStorage.setItem(KEY, next);
    } catch {
      // private window: the choice lasts until the page reloads
    }
    setTheme(next);
  }, [theme]);
  return [theme, toggle];
}
