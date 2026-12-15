#ifndef _BOARD_CONFIG_H_
#define _BOARD_CONFIG_H_

#include <driver/gpio.h>
#include <driver/spi_master.h>

#define AUDIO_INPUT_SAMPLE_RATE  16000
#define AUDIO_OUTPUT_SAMPLE_RATE 24000

#define BOOT_BUTTON_GPIO        GPIO_NUM_0

/* INMP441 单麦：BCLK=4 WS=5 DIN=6（L/R 接 GND，走左声道） */
#define AUDIO_I2S_MIC_GPIO_WS   GPIO_NUM_5
#define AUDIO_I2S_MIC_GPIO_SCK  GPIO_NUM_4
#define AUDIO_I2S_MIC_GPIO_DIN  GPIO_NUM_6

/* MAX98357A：BCLK=15 LRCK=16 DOUT=17 */
#define AUDIO_I2S_SPK_GPIO_DOUT GPIO_NUM_17
#define AUDIO_I2S_SPK_GPIO_BCLK GPIO_NUM_15
#define AUDIO_I2S_SPK_GPIO_LRCK GPIO_NUM_16

#define DISPLAY_WIDTH       360
#define DISPLAY_HEIGHT      360
// Rotate the RGB565 tiles and touch samples in software. Keep ST77916 in native mode.
#define DISPLAY_ROTATE_180  1
#define DISPLAY_MIRROR_X    false
#define DISPLAY_MIRROR_Y    false
#define DISPLAY_SWAP_XY     false
#define DISPLAY_OFFSET_X    0
#define DISPLAY_OFFSET_Y    0

#define LCD_HOST                SPI2_HOST
#define LCD_PIN_NUM_PCLK        GPIO_NUM_12
#define LCD_PIN_NUM_MOSI        GPIO_NUM_11
#define LCD_PIN_NUM_CS          GPIO_NUM_10
#define LCD_PIN_NUM_DC          GPIO_NUM_14
#define LCD_PIN_NUM_RST         GPIO_NUM_9
#define LCD_PIN_NUM_BL          GPIO_NUM_8

#define LCD_H_RES               360
#define LCD_V_RES               360
#define LCD_BIT_PER_PIXEL       16

#define TOUCH_I2C_SDA          GPIO_NUM_1
#define TOUCH_I2C_SCL          GPIO_NUM_2

#define DISPLAY_BACKLIGHT_PIN           LCD_PIN_NUM_BL
#define DISPLAY_BACKLIGHT_OUTPUT_INVERT true   /* 背光低电平点亮 */

// Addresses are resolved by xiaoban_lan after Wi-Fi connects.

#endif // _BOARD_CONFIG_H_
