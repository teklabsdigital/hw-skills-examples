# Architecture

How the circuit is split into blocks, and how power and signals pass between them. The schematic is one sheet in labelled blocks; the tables behind this page (modules, rails, the nets between modules, the nets kept apart) are in [rails.md](rails.md). Each block's figures are worked out in [calculations.md](calculations.md).

## The shape

The board is a 125 mm five-pointed star, hollow, with a frame 10 mm wide (DC-188, DC-189), above a stem 30 mm wide (DC-174). The 50 LEDs sit round the star's outline, 25 on the front and 25 on the back, each with its own 100 nF capacitor on the same face. On the star the front copper is a solid +5V plane and the back a solid ground plane (DC-201). The heat-guard thermistor TH201 sits on the star's front, where the board is hottest (DC-181). Every other part is on the stem's front, with ground copper on its back. The 12 V jack is at the stem's foot, pointing down.

![The routed board, front](images/render-top.png)

## Power

```text
12 V plug pack -> J101 -> F101 fuse -> D101 reverse diode -> +VIN (D102 TVS to ground)
+VIN -> U201 AP64200 buck (enable: SW601 and TH201) -> +5V -> 50 LEDs, U701 buffer, U401
+5V  -> U401 HT7333-A -> +3V3 -> U901 microcontroller, button and SWD pulls
```

- **Input protection** (block 100): the jack, then the resettable fuse, then the reverse-polarity Schottky, then the TVS, in that order (DC-123). It blocks a reversed plug pack, clamps a surge below the buck's 42 V rating, and the fuse trips on a short. It stays live while the plug pack is in, drawing only the enable divider's microamps with the switch off. Calculation: [input_protection](calculations/input_protection.md).
- **Buck converter** (block 200): the AP64200 makes 5 V at up to about 1 A from +VIN at 500 kHz, with the datasheet's own 5 V part values (Table 1). The power switch SW601 pulls its enable pin to ground for off (DC-071, DC-079); the thermistor TH201 is the low leg of the enable divider, so a hot star turns 5 V off (DC-132, DC-138). FB101 and C101 hold room for an input filter, fitted only if the bring-up radio check asks for it (DC-210, DC-212). Calculations: [buck-design](calculations/buck-design.md), [buck_en](calculations/buck_en.md), [simulation](calculations/simulation.md).
- **3.3 V regulator** (block 400): the HT7333-A makes 3.3 V from 5 V for the microcontroller only (DC-090). Calculation: [ldo_3v3](calculations/ldo_3v3.md).

## Control

- **Microcontroller** (block 900): the STM32C011F6P6 (DC-130) with its supply capacitors and NRST capacitor; no BOOT0 jumper (DC-140). It reads the button on PA0 and sends the LED data on PA7 from its SPI (DC-139). It runs from its internal 48 MHz clock; there is no crystal. Calculation: [mcu_supply](calculations/mcu_supply.md).
- **SWD header** (block 500): the 10-pin 1.27 mm header for the programmer, with the SWDIO pull-up (FR-09).
- **User controls** (block 600): the slide switch on the buck's enable, and the pattern button with its pull-up, RC filter and ESD diode. The button is debounced in hardware only (DC-158). Calculation: [button](calculations/button.md).

## LEDs

- **LED data buffer** (block 700): the 74AHCT1G125 lifts the 3.3 V data to 5 V, which the LEDs need at the top of their supply range (DC-106). A pull-down holds the line low while the microcontroller is in reset (DC-094); a series resistor slows the edge into the first LED. Calculations: [led_data](calculations/led_data.md), [topper_data](calculations/topper_data.md).
- **LED chain** (block 800): 50 SK6805MICRO-J LEDs in one chain, round the front outline and then round the back (DC-175), with a series resistor and a test pad at the end. The firmware caps the brightness at 25 % (DC-132, DC-192). Calculations: [led_chain](calculations/led_chain.md), [topper_5v](calculations/topper_5v.md), [thermal_topper](calculations/thermal_topper.md).

## Behaviour

- **Off:** the switch holds the buck's enable low; the LEDs are dark.
- **Start-up:** 5 V rises, then 3.3 V; the LED data is held low through reset; the firmware starts the last pattern chosen (DC-240).
- **Running:** a tap steps the pattern, a hold steps the brightness (DC-241).
- **Faults:** a reversed plug pack is blocked; a surge is clamped; a short on +VIN trips the fuse; a short on 5 V makes the buck limit its current; a hot star turns 5 V off; too high a 5 V is not guarded (DC-133).
