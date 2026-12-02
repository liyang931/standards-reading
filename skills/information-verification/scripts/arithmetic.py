"""Small decimal arithmetic interpreter with explicitly supported units."""

from decimal import Decimal, DecimalException, Inexact, localcontext

UNITS = {
    "元": ("CNY", "1"), "CNY": ("CNY", "1"), "万元": ("CNY", "10000"),
    "亿元": ("CNY", "100000000"), "USD": ("USD", "1"), "ratio": ("ratio", "1"),
    "%": ("ratio", "0.01"), "m": ("m", "1"), "cm": ("m", "0.01"),
    "mm": ("m", "0.001"), "km": ("m", "1000"), "kg": ("kg", "1"),
    "g": ("kg", "0.001"), "m2": ("m2", "1"), "cm2": ("m2", "0.0001"),
    "count": ("count", "1"),
}


class CalculationError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def quantity(value):
    if value["unit"] not in UNITS:
        raise CalculationError("UNIT_ERROR", f"未支持的单位 {value['unit']}")
    name, factor = UNITS[value["unit"]]
    return Decimal(value["amount"]) * Decimal(factor), name


def calculate(expression, expected, references):
    if expression is None or expected is None:
        raise CalculationError("CALC_SPEC", "缺少表达式或待核结果")
    with localcontext() as context:
        context.prec = 80
        context.traps[Inexact] = True
        try:
            inputs = []
            for item in expression["args"]:
                if "ref" not in item:
                    inputs.append(quantity(item))
                elif item["ref"] in references:
                    inputs.append(references[item["ref"]])
                else:
                    raise CalculationError("CALC_REFERENCE", f"无可用计算依赖 {item['ref']}")
            result, unit = apply(expression["op"], inputs)
            target, target_unit = quantity(expected)
            if target_unit != unit:
                raise CalculationError("UNIT_ERROR", f"结果单位 {unit} 和目标单位 {target_unit} 不一致")
            return result, unit, result == target
        except DecimalException as error:
            raise CalculationError("CALC_ARITHMETIC", "算术未能精确表示或除数无效") from error


def apply(op, inputs):
    if op in {"multiply", "divide", "subtract"} and len(inputs) != 2:
        raise CalculationError("CALC_SPEC", f"{op} 必须有两个操作数")
    if op == "multiply":
        (left, first), (right, second) = inputs
        if first == "ratio" or second == "ratio":
            return left * right, second if first == "ratio" else first
    elif op == "divide":
        (left, first), (right, second) = inputs
        if right == 0:
            raise CalculationError("CALC_ARITHMETIC", "除数为零")
        if first == second or second == "ratio":
            return left / right, "ratio" if first == second else first
    else:
        values, units = zip(*inputs)
        if len(set(units)) == 1:
            if op == "subtract":
                return values[0] - values[1], units[0]
            return {"add": sum, "min": min, "max": max}[op](values), units[0]
    raise CalculationError("UNIT_ERROR", f"不支持的运算量纲 {op}")


def decimal_text(value):
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text

