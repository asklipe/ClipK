module.exports.enrich = function (value) {
  console.log("increment", value);
  if (!Number.isSafeInteger(value)) {
    throw new TypeError("expected a safe integer");
  }
  return value + 1;
};
