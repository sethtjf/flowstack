import noArbitraryValue from "./rules/no-arbitrary-value.js";
import noRawColor from "./rules/no-raw-color.js";
import preferComponent from "./rules/prefer-component.js";
import radiusScale from "./rules/radius-scale.js";
import spacingScale from "./rules/spacing-scale.js";
import zIndexScale from "./rules/z-index-scale.js";

export default {
  meta: { name: "ui" },
  rules: {
    "no-arbitrary-value": noArbitraryValue,
    "no-raw-color": noRawColor,
    "prefer-component": preferComponent,
    "radius-scale": radiusScale,
    "spacing-scale": spacingScale,
    "z-index-scale": zIndexScale,
  },
};
