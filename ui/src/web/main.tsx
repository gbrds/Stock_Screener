import "@ui-sdk/core/web.css"
import "../shared/tokens.css"
import "../shared/shared.css"
import "../shared/ui-sdk-theme.css"
import "./web.css"

import { createRoot } from "react-dom/client"
import { App } from "./App"

createRoot(document.getElementById("root")!).render(<App />)
