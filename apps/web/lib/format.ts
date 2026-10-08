export function formatMoney(value: string, currency: string) {
  const negative = value.startsWith("-");
  const unsigned = negative ? value.slice(1) : value;
  const [whole = "0", fraction = ""] = unsigned.split(".", 2);
  const currencyDefaults = new Intl.NumberFormat("en-IN", { style: "currency", currency });
  const exactFractionDigits = Math.max(
    currencyDefaults.resolvedOptions().maximumFractionDigits ?? 2,
    fraction.replace(/0+$/, "").length,
  );
  const exactFraction = fraction.padEnd(exactFractionDigits, "0").slice(0, exactFractionDigits);
  const groupedInteger = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 })
    .formatToParts(BigInt(whole || "0"))
    .map((part) => part.value)
    .join("");
  const currencyParts = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    minimumFractionDigits: exactFractionDigits,
    maximumFractionDigits: exactFractionDigits,
  }).formatToParts(negative ? -1 : 1);
  let replacedInteger = false;
  return currencyParts
    .map((part) => {
      if (part.type === "integer") {
        if (replacedInteger) return "";
        replacedInteger = true;
        return groupedInteger;
      }
      if (part.type === "group") return "";
      if (part.type === "fraction") return exactFraction;
      if (part.type === "minusSign" && !negative) return "";
      return part.value;
    })
    .join("");
}
