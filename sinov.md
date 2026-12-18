---
title: Sinov fayli
---

# MD Körgiç: sinov fayli

Oddiy **qalin**, *qiyshiq*, ~~çizilgan~~ va `kod` matn. [Sayt havolasi](https://example.com) va [pastga](#jadval).

## Röyxatlar

- Birinçi
  - Ichki bölim
- Ikkinçi

1. Bir
2. Ikki

- [x] Bajarilgan
- [ ] Bajarilmagan

## Kod

```python
def salom(ism: str) -> str:
    return f"Salom, {ism}!"  # izoh
```

```cpp
#include <iostream>
int main() { std::cout << "Salom\n"; }
```

## Jadval

| Nom | Qiymat | Izoh |
|:----|-------:|------|
| Alfa | 1 | birinçi |
| Beta | 22 | ikkinçi |

> Iqtibos: ilm — nur.

Izoh[^1].

[^1]: Bu izoh matni.

<details><summary>Yaşirin</summary>Ichida matn bor.</details>

Xavfsizlik sinovi: pastdagi ikki qator körinmasligi va oyna nomi özgarmasligi kerak.

<img src="x" onerror="document.title='XSS'">
<script>document.title='XSS'</script>

## Jadval

Oxiri.

## Jonli yangilanish

Bu qator fayl özgargaç özi paydo böldi.

## Formulalar

Satr ichida: $E = mc^2$ va $\frac{a}{b} + \sqrt{x^2+y^2}$. Pul: $5 va $10 oddiy matn qoladi.

$$
\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}
$$

$$\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}$$

## Sxema

```mermaid
flowchart LR
  A[Fayl] --> B{Markdown?}
  B -- ha --> C[Chizish]
  B -- yo'q --> D[Xato]
```

```mermaid
sequenceDiagram
  Foydalanuvchi->>Korgich: fayl ochish
  Korgich-->>Foydalanuvchi: tayyor
```

```mermaid
bu noto'g'ri sxema
```
