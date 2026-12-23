tailwind.config = {
  darkMode: "class",
  theme: {
    extend: {
      "colors": {
        "surface-bright": "#2f3952",
        "on-surface-variant": "#bacac3",
        "inverse-primary": "#006b58",
        "outline": "#85948e",
        "inverse-on-surface": "#263049",
        "on-primary-fixed": "#002019",
        "tertiary": "#ffffff",
        "on-primary": "#00382d",
        "background": "#07122a",
        "on-tertiary-fixed-variant": "#930014",
        "on-tertiary-container": "#c31f29",
        "error": "#ffb4ab",
        "on-tertiary-fixed": "#410004",
        "tertiary-container": "#ffdad7",
        "primary-fixed-dim": "#38debb",
        "error-container": "#93000a",
        "surface-container-lowest": "#030d25",
        "on-error-container": "#ffdad6",
        "surface-container": "#151f37",
        "on-primary-container": "#00725e",
        "secondary-fixed-dim": "#b9c7e4",
        "on-background": "#d9e2ff",
        "on-primary-fixed-variant": "#005142",
        "on-secondary-fixed-variant": "#39475f",
        "on-tertiary": "#68000b",
        "tertiary-fixed": "#ffdad7",
        "surface-variant": "#2a344e",
        "secondary-fixed": "#d6e3ff",
        "surface-tint": "#38debb",
        "on-secondary-container": "#abb9d6",
        "secondary-container": "#3c4962",
        "secondary": "#b9c7e4",
        "primary-fixed": "#5ffbd6",
        "outline-variant": "#3c4a45",
        "on-surface": "#d9e2ff",
        "on-secondary-fixed": "#0d1c32",
        "on-secondary": "#233148",
        "primary": "#ffffff",
        "on-error": "#690005",
        "surface-container-high": "#1f2942",
        "surface-dim": "#07122a",
        "surface-container-highest": "#2a344e",
        "surface-container-low": "#101b33",
        "surface": "#07122a",
        "tertiary-fixed-dim": "#ffb3ae",
        "primary-container": "#5ffbd6",
        "inverse-surface": "#d9e2ff"
      },
      "borderRadius": {
        "DEFAULT": "0.125rem",
        "lg": "0.25rem",
        "xl": "0.5rem",
        "full": "0.75rem"
      },
      "spacing": {
        "gutter": "16px",
        "margin-desktop": "32px",
        "container-max": "1440px",
        "margin-mobile": "16px",
        "unit": "4px"
      },
      "fontFamily": {
        "headline-md": ["Inter"],
        "display-lg": ["Inter"],
        "body-lg": ["Inter"],
        "label-sm": ["JetBrains Mono"],
        "headline-lg": ["Inter"],
        "code-md": ["JetBrains Mono"],
        "body-md": ["Inter"]
      },
      "fontSize": {
        "headline-md": ["24px", { "lineHeight": "32px", "fontWeight": "600" }],
        "display-lg": ["48px", { "lineHeight": "56px", "letterSpacing": "-0.02em", "fontWeight": "700" }],
        "body-lg": ["18px", { "lineHeight": "28px", "fontWeight": "400" }],
        "label-sm": ["12px", { "lineHeight": "16px", "letterSpacing": "0.05em", "fontWeight": "500" }],
        "headline-lg": ["32px", { "lineHeight": "40px", "letterSpacing": "-0.01em", "fontWeight": "600" }],
        "code-md": ["14px", { "lineHeight": "20px", "fontWeight": "400" }],
        "body-md": ["16px", { "lineHeight": "24px", "fontWeight": "400" }]
      }
    }
  }
}
