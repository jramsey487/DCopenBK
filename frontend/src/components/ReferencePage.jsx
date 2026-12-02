import React, { useState } from "react";
import {
  Box,
  Button,
  Dialog,
  DialogContent,
  IconButton,
  Paper,
  Typography,
} from "@mui/material";
import ZoomInIcon from "@mui/icons-material/ZoomIn";
import CloseIcon from "@mui/icons-material/Close";
import HandbookPage from "./applications/HandbookPage";

const diagrams = [
  {
    title: "Court formations",
    description:
      "Stadium and Harris (counterclockwise), Grandstand and Court 4 (clockwise), with position numbers, net positions, captain, bench and entry order.",
    src: "/reference/court-diagrams-slide-1.svg",
    alt: "Court formation diagrams for Stadium, Harris, Grandstand and Court 4.",
  },
  {
    title: "Court 5 and team changes",
    description:
      "Court 5 split formation and the team-change sequence, including replacement net positions and umbrella holders.",
    src: "/reference/court-diagrams-slide-2.svg",
    alt: "Court 5 split formation and team-change example.",
  },
];

export default function ReferencePage() {
  const [zoomedDiagram, setZoomedDiagram] = useState(null);

  return (
    <Box className="page" sx={{ maxWidth: 1180, mx: "auto", mt: 2, px: 2, pb: 4 }}>
      <Typography variant="h4" component="h1" sx={{ mb: 1 }}>
        Reference
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Court formations, team-change instructions and the ballcrew handbook in one place.
      </Typography>

      <Typography variant="h5" component="h2" sx={{ mb: 1.5 }}>
        Court and team diagrams
      </Typography>
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" }, gap: 2, mb: 4 }}>
        {diagrams.map((diagram) => (
          <Paper key={diagram.src} variant="outlined" sx={{ p: 2, minWidth: 0 }}>
            <Typography variant="h6" component="h3" sx={{ mb: 0.5 }}>
              {diagram.title}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
              {diagram.description}
            </Typography>
            <Button
              onClick={() => setZoomedDiagram(diagram)}
              aria-label={`Enlarge ${diagram.title}`}
              sx={{ display: "block", width: "100%", p: 0, minWidth: 0, lineHeight: 0 }}
            >
              <Box
                component="img"
                src={diagram.src}
                alt={diagram.alt}
                loading="lazy"
                sx={{ display: "block", width: "100%", height: "auto", borderRadius: 1 }}
              />
              <Box sx={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 0.5, py: 1, lineHeight: 1.5 }}>
                <ZoomInIcon fontSize="small" />
                <Typography variant="caption">Tap to enlarge</Typography>
              </Box>
            </Button>
          </Paper>
        ))}
      </Box>

      <Box sx={{ borderTop: 1, borderColor: "divider", pt: 3 }}>
        <Typography variant="h5" component="h2" sx={{ mb: 1 }}>
          Ballcrew handbook
        </Typography>
        <Typography color="text.secondary" sx={{ mb: 2 }}>
          Read or download the handbook below. If the embedded viewer is not supported on your device, open it in a new tab.
        </Typography>
        <HandbookPage />
      </Box>

      <Dialog
        open={Boolean(zoomedDiagram)}
        onClose={() => setZoomedDiagram(null)}
        fullWidth
        maxWidth="xl"
        aria-labelledby="reference-diagram-dialog-title"
      >
        <Box sx={{ display: "flex", alignItems: "center", justifyContent: "space-between", px: 2, py: 1 }}>
          <Typography id="reference-diagram-dialog-title" variant="h6">
            {zoomedDiagram?.title || "Diagram"}
          </Typography>
          <IconButton onClick={() => setZoomedDiagram(null)} aria-label="Close enlarged diagram">
            <CloseIcon />
          </IconButton>
        </Box>
        <DialogContent sx={{ pt: 0 }}>
          {zoomedDiagram ? (
            <Box
              component="img"
              src={zoomedDiagram.src}
              alt={zoomedDiagram.alt}
              sx={{ display: "block", width: "100%", height: "auto" }}
            />
          ) : null}
        </DialogContent>
      </Dialog>
    </Box>
  );
}
