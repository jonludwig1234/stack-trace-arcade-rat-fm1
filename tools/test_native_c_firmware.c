/* SPDX-License-Identifier: GPL-3.0-only WITH GPL-3.0-linking-exception
 * Test runner for native M-VAVE FM-1 C firmware core & bridge.
 */
#include "pac_core.h"
#include "pac_demo_songs.h"
#include "fm1_flash_hw.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>

/* Mock FM-1 SDK hooks required by fm1_pac_bridge.c */
struct fm1_controls {
    uint32_t keys;
    uint32_t buttons;
    int16_t  encoders[7];
    uint16_t knob;
    uint16_t battery;
};

static struct fm1_controls mock_controls_state;
static int screen_submit_count = 0;

void fm1_controls_read(struct fm1_controls *state) {
    *state = mock_controls_state;
}

int fm1_screen_submit(unsigned x, unsigned y, unsigned w, unsigned h, uint16_t *pixels, size_t count) {
    (void)x; (void)y; (void)w; (void)h; (void)pixels; (void)count;
    screen_submit_count++;
    return 0;
}

int fm1_screen_pending(void) {
    return 0;
}

void fm1_screen_fill(unsigned x, unsigned y, unsigned w, unsigned h, uint16_t color) {
    (void)x; (void)y; (void)w; (void)h; (void)color;
}

/* Mock band blitter for Host-vs-Device Band Renderer parity check */
static uint16_t band_assemble_buf[FM1_SCREEN_SIZE * FM1_SCREEN_SIZE];
static int mock_band_blit(unsigned x, unsigned y, unsigned w, unsigned h,
                          const uint16_t *pixels, size_t count) {
    assert(x == 0 && w == FM1_SCREEN_SIZE);
    assert(y + h <= FM1_SCREEN_SIZE);
    assert(count == (size_t)w * h);
    memcpy(&band_assemble_buf[y * FM1_SCREEN_SIZE], pixels, count * sizeof(uint16_t));
    return 0;
}

/* External bridge functions */
extern void fm1_pacman_init(void);
extern void fm1_pacman_update_controls(void);
extern void fm1_pacman_tick_frame(void);
extern int  fm1_pacman_poll_toggle(uint32_t buttons);
extern int  fm1_pacman_active(void);
extern void fm1_pacman_audio_mix(int32_t *rendered);
extern const pac_machine_t *fm1_pacman_get_machine(void);

int main(void) {
    printf("=========================================================================\n");
    printf("       NATIVE C FIRMWARE UNIT TEST & HARDWARE BRIDGE VALIDATION          \n");
    printf("=========================================================================\n\n");

    /* 1. Initialize Pac-Man Core directly */
    printf("1. Initializing pac_machine_t Core...\n");
    pac_machine_t machine;
    memset(&machine, 0, sizeof(machine));
    pac_core_init(&machine);
    assert(machine.mode == PAC_MODE_ARCADE);
    printf("   ✓ Pac-Man Core initialized cleanly in PAC_MODE_ARCADE.\n");

    /* 2. Run 300 CPU execution frames (emulating 5 seconds of arcade hardware) */
    printf("2. Running 300 native Z80 CPU execution & video render frames...\n");
    for (int frame = 0; frame < 300; frame++) {
        /* Emulate coin insert at frame 10 */
        if (frame == 10) machine.key_coin = true;
        if (frame == 15) machine.key_coin = false;

        /* Emulate 1P start at frame 30 */
        if (frame == 30) machine.key_start1 = true;
        if (frame == 35) machine.key_start1 = false;

        /* Emulate joystick movement */
        if (frame >= 40 && frame < 80) machine.key_left = true;
        else machine.key_left = false;

        pac_core_frame(&machine);
    }
    printf("   ✓ 300 frames executed! Z80 PC=0x%04X, SP=0x%04X\n", machine.cpu.pc, machine.cpu.sp);

    /* 3. Verify Video Framebuffer Output */
    printf("3. Verifying ST7789 Framebuffer (240x240 RGB565)...\n");
    int non_zero_pixels = 0;
    for (int p = 0; p < FM1_SCREEN_SIZE * FM1_SCREEN_SIZE; p++) {
        if (machine.screen_buffer[p] != 0) non_zero_pixels++;
    }
    printf("   ✓ Framebuffer active! Non-black pixels rendered: %d / %d\n", non_zero_pixels, FM1_SCREEN_SIZE * FM1_SCREEN_SIZE);
    assert(non_zero_pixels > 0);

    /* 4. Verify Namco WSG Audio Synthesis DMA buffer & bounds */
    printf("4. Verifying Namco 3-Voice WSG Audio DMA PCM generation & bounds...\n");
    int32_t pcm_buffer[256];
    memset(pcm_buffer, 0, sizeof(pcm_buffer));
    wsg_write(&machine.wsg, 0x05, 0xFF); /* Out-of-range waveform masked to 0..7 */
    wsg_write(&machine.wsg, 0x11, 0x04);
    wsg_write(&machine.wsg, 0x15, 0x0F);
    pac_core_audio(&machine, pcm_buffer, 128);
    int non_zero_audio = 0;
    for (int i = 0; i < 256; i++) {
        if (pcm_buffer[i] != 0) non_zero_audio++;
        assert(pcm_buffer[i] > -1000000 && pcm_buffer[i] < 1000000);
    }
    assert(non_zero_audio > 0);
    wsg_render_stereo(&machine.wsg, NULL, 128);
    wsg_render_stereo(&machine.wsg, pcm_buffer, 0);
    printf("   ✓ Audio DMA block synthesized %d non-zero PCM samples without clipping/OOB.\n", non_zero_audio);

    /* 5. Test God Mode Cheat Toggle */
    printf("5. Testing God Mode Invincibility Patching & Level Skip...\n");
    assert(machine.god_mode == false);
    pac_core_toggle_cheat(&machine);
    assert(machine.god_mode == true);
    pac_core_toggle_cheat(&machine);
    assert(machine.god_mode == false);
    
    /* Test Level Advance */
    uint8_t prev_lvl = machine.ram[0x4e13 - 0x4000];
    machine.ram[0x4e0e - 0x4000] = 120;
    pac_core_advance_level(&machine);
    assert(machine.ram[0x4e13 - 0x4000] == (uint8_t)(prev_lvl + 1)); /* Level advanced cleanly */
    assert(machine.ram[0x4e0e - 0x4000] == 0);    /* Dots eaten reset to 0 for fresh maze */
    assert(machine.ram[0x4e14 - 0x4000] == 1);    /* Energizer subsystem active for power pills */
    assert(machine.ram[98] == 0x10);              /* 240 pellets populated */
    assert(machine.ram[100] == 0x14);             /* Power pills (energizers) populated */
    assert(machine.key_rack_advance == 1);         /* Hardware rack advance active */
    printf("   ✓ God mode memory patch and full pellet/power-pill level skip verified.\n");

    /* 6. Test Namco Synth Mode Toggle */
    printf("6. Testing Namco Synth Groovebox Mode Toggle...\n");
    assert(machine.mode == PAC_MODE_ARCADE);
    pac_core_toggle_mode(&machine);
    assert(machine.mode == PAC_MODE_SYNTH);
    pac_core_toggle_mode(&machine);
    assert(machine.mode == PAC_MODE_ARCADE);
    printf("   ✓ Machine mode cleanly toggled between Arcade and Namco Synth.\n");

    /* 7. Test FM-1 Hardware Bridge (Silicone Keys, Buttons, Edges, Holds, Modes, Combos) */
    printf("7. Testing FM-1 Hardware Bridge & Controls...\n");
    memset(&mock_controls_state, 0, sizeof(mock_controls_state));
    fm1_pacman_init();
    const pac_machine_t *bm = fm1_pacman_get_machine();
    assert(bm != NULL);
    assert(fm1_pacman_active() == 1);

    /* 7a. Press & hold D-Pad keys (12=L, 14=U, 16=D, 17=R), then release */
    mock_controls_state.keys = (1U << 12) | (1U << 14);
    fm1_pacman_update_controls();
    assert(bm->key_left == true && bm->key_up == true && bm->key_down == false && bm->key_right == false);
    mock_controls_state.keys = (1U << 16) | (1U << 17);
    fm1_pacman_update_controls();
    assert(bm->key_left == false && bm->key_up == false && bm->key_down == true && bm->key_right == true);
    mock_controls_state.keys = 0;
    fm1_pacman_update_controls();
    assert(bm->key_down == false && bm->key_right == false);

    /* 7b. Stray non-D-Pad silicone keys in Arcade mode must NOT hijack WSG synth voices */
    mock_controls_state.keys = (1U << 0) | (1U << 5);
    fm1_pacman_update_controls();
    assert(bm->synth.voices[0].active == false && bm->synth.voices[1].active == false);
    mock_controls_state.keys = 0;
    fm1_pacman_update_controls();

    /* 7c. Coin & Start: rising edge latched across multiple control polls before frame tick, and held state */
    mock_controls_state.buttons = (1U << 0) | (1U << 1);
    fm1_pacman_update_controls();
    assert(bm->key_coin == true && bm->key_start1 == true);
    mock_controls_state.buttons = 0; /* rapid release before frame tick */
    fm1_pacman_update_controls();
    assert(bm->key_coin == true && bm->key_start1 == true); /* latched until frame consumes */
    fm1_pacman_tick_frame();
    fm1_pacman_update_controls();
    assert(bm->key_coin == false && bm->key_start1 == false);

    /* Rapid successive coin presses */
    mock_controls_state.buttons = (1U << 0);
    fm1_pacman_update_controls();
    assert(bm->key_coin == true);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    fm1_pacman_update_controls();
    assert(bm->key_coin == false);
    mock_controls_state.buttons = (1U << 0);
    fm1_pacman_update_controls();
    assert(bm->key_coin == true);
    mock_controls_state.buttons = 0;
    fm1_pacman_tick_frame();

    /* 7d. God Mode toggle via Button 2 (STOP) */
    assert(bm->god_mode == false);
    mock_controls_state.buttons = (1U << 2);
    fm1_pacman_update_controls();
    assert(bm->god_mode == true);
    mock_controls_state.buttons = (1U << 2); /* hold does not re-toggle */
    fm1_pacman_update_controls();
    assert(bm->god_mode == true);
    mock_controls_state.buttons = 0;
    fm1_pacman_update_controls();
    mock_controls_state.buttons = (1U << 2);
    fm1_pacman_update_controls();
    assert(bm->god_mode == false);
    mock_controls_state.buttons = 0;
    fm1_pacman_update_controls();

    /* 7e. Mode toggle via Button 3 (MUTE) clears held Arcade D-Pad keys and enables Synth keys */
    mock_controls_state.keys = (1U << 12); /* hold Left */
    fm1_pacman_update_controls();
    assert(bm->key_left == true);
    mock_controls_state.buttons = (1U << 3);
    fm1_pacman_update_controls();
    assert(bm->mode == PAC_MODE_SYNTH);
    assert(bm->key_left == false); /* cleared on mode change */
    mock_controls_state.buttons = 0;
    mock_controls_state.keys = (1U << 0); /* play C3 in Synth mode */
    fm1_pacman_update_controls();
    assert(bm->synth.voices[0].active == true && bm->wsg.voices[0].volume > 0);
    mock_controls_state.keys = 0;
    fm1_pacman_update_controls();
    assert(bm->synth.voices[0].active == false && bm->wsg.voices[0].volume == 0);

    /* Encoder 1 waveform wrap-around 0..7 */
    mock_controls_state.encoders[1] = -1;
    fm1_pacman_update_controls();
    assert(bm->synth.current_waveform == 7);
    mock_controls_state.encoders[1] = 1;
    fm1_pacman_update_controls();
    assert(bm->synth.current_waveform == 0);
    mock_controls_state.encoders[1] = 0;

    /* 7f. REC+MUTE (0x09) combo toggles active state and silences audio_mix */
    assert(fm1_pacman_poll_toggle(0x09U) == 1);
    assert(fm1_pacman_active() == 0);
    memset(pcm_buffer, 0, sizeof(pcm_buffer));
    fm1_pacman_audio_mix(pcm_buffer);
    for (int i = 0; i < 256; i++) assert(pcm_buffer[i] == 0);
    fm1_pacman_audio_mix(NULL); /* null safety */
    assert(fm1_pacman_poll_toggle(0x09U) == 0); /* holding combo does not re-toggle */
    assert(fm1_pacman_poll_toggle(0x00U) == 0);
    assert(fm1_pacman_poll_toggle(0x09U) == 1);
    assert(fm1_pacman_active() == 1);
    printf("   ✓ FM-1 Hardware Bridge keys, edges, holds, modes, encoders & combos verified.\n");

    /* 8. Test Dual-Hardware Flash Identification & Driver Compatibility */
    printf("8. Testing Dual-Hardware Flash Identification (Old Rev 1 & New Rev 2)...\n");

    /* 8a. Test Old FM-1 Hardware (Puya P25Q80H, JEDEC ID 0x856014) */
    int ret_puya = fm1_flash_hw_init(FM1_JEDEC_PUYA_P25Q80H);
    assert(ret_puya == 0);
    const fm1_flash_hw_info_t *info_puya = fm1_flash_hw_get_info();
    assert(info_puya->rev == FM1_HW_REV1_PUYA);
    assert(info_puya->jedec_id == 0x856014U);
    assert(info_puya->status_register_unprotected == true);
    printf("   ✓ Old FM-1 verified: %s (JEDEC 0x%06X) - %s\n", info_puya->chip_name, info_puya->jedec_id, info_puya->batch_desc);

    /* 8b. Test New FM-1 Hardware (UCUN UC25HQ80, JEDEC ID 0xB36014) */
    int ret_ucun = fm1_flash_hw_init(FM1_JEDEC_UCUN_UC25HQ80);
    assert(ret_ucun == 0);
    const fm1_flash_hw_info_t *info_ucun = fm1_flash_hw_get_info();
    assert(info_ucun->rev == FM1_HW_REV2_UCUN);
    assert(info_ucun->jedec_id == 0xB36014U);
    assert(info_ucun->status_register_unprotected == true);
    printf("   ✓ New FM-1 verified: %s (JEDEC 0x%06X) - %s\n", info_ucun->chip_name, info_ucun->jedec_id, info_ucun->batch_desc);

    /* 8c. Test Generic JEDEC SPI NOR Compatibility (0xEF4014 / 0xC84014) */
    assert(fm1_flash_hw_is_supported_id(FM1_JEDEC_WINBOND_W25Q80) == true);
    assert(fm1_flash_hw_is_supported_id(FM1_JEDEC_GD_GD25Q80) == true);
    assert(fm1_flash_hw_is_supported_id(0x123456) == false); /* Unknown invalid chip rejected */
    printf("   ✓ Generic JEDEC 8Mbit SPI NOR fallback verified; invalid IDs rejected safely.\n");

    /* 9. Test NVRAM Persistence & CRC32 Integrity on Both Hardware Revisions */
    printf("9. Testing NVRAM High Score Persistence & CRC32 Verification...\n");

    /* Write test leaderboard payload on New Hardware (UCUN 0xB36014) */
    const char *test_leaderboard_payload = "PAC:BIL:3333360;DKG:ACE:1200000;GAL:KID:999990;";
    size_t payload_len = strlen(test_leaderboard_payload) + 1;
    int save_res = fm1_nvram_save(test_leaderboard_payload, payload_len);
    assert(save_res == 0);

    /* Read back and verify CRC */
    char readback_buf[256];
    size_t readback_size = 0;
    int load_res = fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size);
    assert(load_res == 0);
    assert(readback_size == payload_len);
    assert(strcmp(readback_buf, test_leaderboard_payload) == 0);
    printf("   ✓ NVRAM save/load on New Hardware (0xB36014) matched 100%% byte-for-byte with valid CRC32.\n");

    /* Switch to Old Hardware (Puya 0x856014) and verify persistence across revision migration */
    ret_puya = fm1_flash_hw_init(FM1_JEDEC_PUYA_P25Q80H);
    assert(ret_puya == 0);
    const char *test_puya_payload = "FROG:HOP:884200;GYR:VEC:775000;AST:ROC:654300;";
    payload_len = strlen(test_puya_payload) + 1;
    save_res = fm1_nvram_save(test_puya_payload, payload_len);
    assert(save_res == 0);

    memset(readback_buf, 0, sizeof(readback_buf));
    load_res = fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size);
    assert(load_res == 0);
    assert(readback_size == payload_len);
    assert(strcmp(readback_buf, test_puya_payload) == 0);
    printf("   ✓ NVRAM save/load on Old Hardware (0x856014) verified with zero data corruption.\n");

    /* Test Erase */
    int erase_res = fm1_nvram_erase();
    assert(erase_res == 0);
    load_res = fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size);
    assert(load_res != 0); /* Empty / erased flash correctly reports uninitialized */
    printf("   ✓ Sector erase and clean uninitialized state verified.\n");

    /* 10. Flash Boundary & Fault-Injection Regression Tests */
    printf("10. Testing Flash Boundaries, Fault Injection & Atomic Save Recovery...\n");
    uint8_t small_buf[16];
    assert(fm1_flash_hw_read(FM1_NVRAM_OFFSET_DEFAULT, NULL, 8) == -1);
    assert(fm1_flash_hw_read(FM1_NVRAM_OFFSET_DEFAULT, small_buf, 0) == -1);
    assert(fm1_flash_hw_read(FM1_NVRAM_OFFSET_DEFAULT, small_buf, (size_t)0xFFFFFFFFU) == -1);
    assert(fm1_flash_hw_write(FM1_NVRAM_OFFSET_DEFAULT, NULL, 8) == -1);
    assert(fm1_flash_hw_write(FM1_NVRAM_OFFSET_DEFAULT, small_buf, 0) == -1);
    assert(fm1_flash_hw_write(FM1_NVRAM_OFFSET_DEFAULT, small_buf, (size_t)0xFFFFFFFFU) == -1);
    assert(fm1_flash_hw_erase_sector(FM1_NVRAM_OFFSET_DEFAULT + 1U) == -1); /* unaligned */
    assert(fm1_flash_hw_erase_sector(FM1_FLASH_TOTAL_BYTES) == -1);         /* OOB */
    assert(fm1_calc_crc32(NULL, 10) == 0);

    /* Oversized NVRAM save rejected */
    static uint8_t huge_payload[FM1_FLASH_SECTOR_SIZE];
    memset(huge_payload, 0xA5, sizeof(huge_payload));
    assert(fm1_nvram_save(huge_payload, sizeof(huge_payload)) == -1);

    /* Commit baseline record, then inject erase/write/read faults */
    const char *committed_v1 = "COMMITTED_V1_LEADERBOARD";
    assert(fm1_nvram_save(committed_v1, strlen(committed_v1) + 1) == 0);

    /* Fault 1: Erase failure preserves committed_v1 */
    fm1_flash_hw_set_mock_faults(-1, -1, 0);
    assert(fm1_nvram_save("ABORTED_ERASE", 14) == -2);
    fm1_flash_hw_set_mock_faults(-1, -1, -1);
    memset(readback_buf, 0, sizeof(readback_buf));
    assert(fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size) == 0);
    assert(strcmp(readback_buf, committed_v1) == 0);

    /* Fault 2: Write failure mid-save preserves committed_v1 */
    fm1_flash_hw_set_mock_faults(-1, 0, -1);
    assert(fm1_nvram_save("ABORTED_WRITE", 14) == -4);
    fm1_flash_hw_set_mock_faults(-1, -1, -1);
    memset(readback_buf, 0, sizeof(readback_buf));
    assert(fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size) == 0);
    assert(strcmp(readback_buf, committed_v1) == 0);

    /* Fault 3: Buffer too small for committed record returns -4 */
    assert(fm1_nvram_load(small_buf, 4, &readback_size) == -4);

    /* Fault 4: Read failure surfaces error */
    fm1_flash_hw_set_mock_faults(0, -1, -1);
    assert(fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size) < 0);
    fm1_flash_hw_set_mock_faults(-1, -1, -1);

    /* Fault 5: Corrupt payload in active slot -> CRC mismatch detected */
    assert(fm1_nvram_erase() == 0);
    assert(fm1_nvram_save("CRC_CHECK_DATA", 15) == 0);
    uint8_t zero_byte = 0x00; /* 1->0 bit flip corrupts payload */
    assert(fm1_flash_hw_write(FM1_NVRAM_OFFSET_DEFAULT + sizeof(fm1_nvram_header_t), &zero_byte, 1) == 0);
    assert(fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size) == -6);

    /* Video & Synth out-of-bounds / NULL safety */
    pac_synth_t bad_synth;
    pac_synth_init(&bad_synth);
    bad_synth.current_waveform = 255;
    pac_synth_draw_ui(&bad_synth, machine.wsg.sound_rom, machine.screen_buffer);
    pac_synth_draw_ui(NULL, machine.wsg.sound_rom, machine.screen_buffer);
    pac_video_render(NULL, machine.ram, machine.sprite_pos, machine.ram, machine.screen_buffer);
    printf("   ✓ Flash boundaries, fault-injection, CRC mismatch & atomic recovery verified.\n");

    /* 11. Firmware On-Device 240x240 ST7789 UI/UX Visual & Interactive Verification */
    printf("11. Testing Firmware On-Device 240x240 UI/UX (Bezel, Synth Oscilloscope & Voice Bars)...\n");
    memset(&mock_controls_state, 0, sizeof(mock_controls_state));
    fm1_pacman_init();
    const pac_machine_t *ui_m = fm1_pacman_get_machine();

    /* 11a. Arcade mode: run frames so VBLANK renders, verify 8px left/right bezel (0x0842) */
    for (int f = 0; f < 120; f++) fm1_pacman_tick_frame();
    assert(ui_m->vblank_enabled == true);
    assert(ui_m->screen_buffer[0] == 0x0842 && ui_m->screen_buffer[7] == 0x0842);
    assert(ui_m->screen_buffer[232] == 0x0842 && ui_m->screen_buffer[239] == 0x0842);

    /* 11b. Toggle to Synth Mode via Button 3 (MUTE) and render oscilloscope UI */
    mock_controls_state.buttons = (1U << 3);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    assert(ui_m->mode == PAC_MODE_SYNTH);

    /* Verify voice 0 indicator bar (x=26..77, y=172..183) is idle panel (0x10A2) */
    assert(ui_m->screen_buffer[178 * 240 + 30] == 0x10A2);

    /* Hold key 0 -> voice 0 bar turns active green (0x07E0) */
    mock_controls_state.keys = (1U << 0);
    fm1_pacman_tick_frame();
    assert(ui_m->screen_buffer[178 * 240 + 30] == 0x07E0);

    /* Snapshot waveform pixels (x=11..130, y=40..158), rotate Encoder 1 -> waveform visually changes */
    uint16_t wave_snap[120];
    for (int x = 0; x < 120; x++) wave_snap[x] = ui_m->screen_buffer[99 * 240 + (11 + x)];
    mock_controls_state.keys = 0;
    mock_controls_state.encoders[1] = 3; /* switch waveform 0 -> 3 */
    fm1_pacman_tick_frame();
    mock_controls_state.encoders[1] = 0;
    assert(ui_m->synth.current_waveform == 3);
    assert(ui_m->screen_buffer[26 * 240 + (16 + 3 * 26 + 4)] == 0x07FF); /* WSG 3 indicator lit */
    assert(ui_m->screen_buffer[26 * 240 + (16 + 0 * 26 + 4)] == 0x2124); /* WSG 0 indicator dim */
    assert(ui_m->screen_buffer[178 * 240 + 30] == 0x10A2); /* voice bar back to idle */
    int wave_diffs = 0;
    for (int x = 0; x < 120; x++) {
        if (ui_m->screen_buffer[99 * 240 + (11 + x)] != wave_snap[x]) {
            wave_diffs++;
        }
    }
    assert(wave_diffs > 0);

    /* 11c. Cycle to Edit Page 1/2 (Btn 0 = REC), test cursor & parameter clamping */
    mock_controls_state.buttons = (1U << 0);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    assert(ui_m->synth.ui_page == UI_PAGE_EDIT);
    assert(ui_m->synth.edit_cursor == 0);
    mock_controls_state.encoders[3] = 1; /* move cursor to VOL (1) */
    mock_controls_state.encoders[2] = 50; /* clamp VOL max = 15 */
    fm1_pacman_tick_frame();
    mock_controls_state.encoders[3] = 0;
    assert(ui_m->synth.edit_cursor == 1);
    assert(ui_m->synth.master_volume == 15);
    mock_controls_state.encoders[2] = -50; /* clamp VOL min = 0 */
    fm1_pacman_tick_frame();
    assert(ui_m->synth.master_volume == 0);
    mock_controls_state.encoders[2] = 12; /* restore VOL = 12 */
    fm1_pacman_tick_frame();
    mock_controls_state.encoders[2] = 0;
    assert(ui_m->synth.master_volume == 12);

    /* 11d. Cycle to System Page 2/2 (Btn 0 = REC), test Save + Confirm Modal protection */
    mock_controls_state.buttons = (1U << 0);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    assert(ui_m->synth.ui_page == UI_PAGE_SYSTEM);

    /* Save via Btn 1 (PLAY), verify toast + NVRAM readable */
    mock_controls_state.buttons = (1U << 1);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    assert(ui_m->synth.toast_frames > 0);
    assert(strcmp(ui_m->synth.toast_msg, "NVRAM SAVED") == 0);

    /* Open Confirm Modal via Btn 2 (STOP), release, cancel via Btn 2 (STOP) -> NVRAM intact */
    mock_controls_state.buttons = (1U << 2);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    fm1_pacman_tick_frame();
    assert(ui_m->synth.ui_page == UI_PAGE_CONFIRM);
    mock_controls_state.buttons = (1U << 2);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    fm1_pacman_tick_frame();
    assert(ui_m->synth.ui_page == UI_PAGE_SYSTEM);
    uint8_t saved_patch[4];
    size_t saved_len = 0;
    assert(fm1_nvram_load(saved_patch, sizeof(saved_patch), &saved_len) == 0);
    assert(saved_len == 4 && saved_patch[0] == 3);

    /* Re-open Confirm Modal, confirm erase via Btn 1 (PLAY) -> returns Home & clears NVRAM */
    mock_controls_state.buttons = (1U << 2);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    mock_controls_state.buttons = (1U << 1);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    assert(ui_m->synth.ui_page == UI_PAGE_HOME);
    assert(fm1_nvram_load(saved_patch, sizeof(saved_patch), &saved_len) != 0);

    /* 11e. Return to Arcade mode (Btn 3 = MUTE) and verify Arcade toast overlay */
    mock_controls_state.buttons = (1U << 3);
    fm1_pacman_tick_frame();
    mock_controls_state.buttons = 0;
    assert(ui_m->mode == PAC_MODE_ARCADE);
    assert(ui_m->synth.toast_frames > 0);
    printf("   ✓ On-device 2-level UI, clamping, confirm protection, toast & Synth UI verified.\n");

    /* 12. Host-vs-Device Band Renderer Pixel Parity */
#ifdef FM1_ENABLE_BAND_RENDERER
    printf("12. Testing Host-vs-Device Band Renderer Pixel Parity...\n");
    pac_video_render(&machine.video, machine.ram, machine.sprite_pos,
                     &machine.ram[0x0FF0], machine.screen_buffer);
    memset(band_assemble_buf, 0, sizeof(band_assemble_buf));
    pac_video_render_bands(&machine.video, machine.ram, machine.sprite_pos,
                           &machine.ram[0x0FF0], mock_band_blit);
    assert(memcmp(machine.screen_buffer, band_assemble_buf, sizeof(band_assemble_buf)) == 0);

    uint16_t synth_full[FM1_SCREEN_SIZE * FM1_SCREEN_SIZE];
    memset(synth_full, 0, sizeof(synth_full));
    memset(band_assemble_buf, 0, sizeof(band_assemble_buf));
    pac_synth_draw_ui(&ui_m->synth, ui_m->wsg.sound_rom, synth_full);
    pac_synth_draw_ui_bands(&ui_m->synth, ui_m->wsg.sound_rom, mock_band_blit);
    assert(memcmp(synth_full, band_assemble_buf, sizeof(band_assemble_buf)) == 0);
    printf("   ✓ Band renderers (Arcade & Synth UI) match full-frame renderers 100%% pixel-for-pixel.\n");
#endif

    /* 13. NVRAM Dual-Slot Fallback, 50-Cycle Ping-Pong & Deterministic Fuzz */
    printf("13. Testing NVRAM Dual-Slot Corruption Fallback & PRNG Fuzz...\n");
    assert(fm1_nvram_erase() == 0);
    assert(fm1_nvram_save("SLOT_A_VALID", 13) == 0);
    assert(fm1_nvram_save("SLOT_B_NEWER", 13) == 0);
    /* Corrupt Slot B payload -> fm1_nvram_load must fall back to Slot A */
    uint8_t corrupt_b = 0x00;
    assert(fm1_flash_hw_write(FM1_NVRAM_OFFSET_BACKUP + sizeof(fm1_nvram_header_t), &corrupt_b, 1) == 0);
    memset(readback_buf, 0, sizeof(readback_buf));
    assert(fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size) == 0);
    assert(strcmp(readback_buf, "SLOT_A_VALID") == 0);

    /* 50-cycle alternating A/B save/load stress */
    for (int cyc = 0; cyc < 50; cyc++) {
        char msg[48];
        snprintf(msg, sizeof(msg), "CYCLE_%03d_CRC_OK", cyc);
        assert(fm1_nvram_save(msg, strlen(msg) + 1) == 0);
        memset(readback_buf, 0, sizeof(readback_buf));
        assert(fm1_nvram_load(readback_buf, sizeof(readback_buf), &readback_size) == 0);
        assert(strcmp(readback_buf, msg) == 0);
    }

    /* Deterministic PRNG fuzz on wsg_write & wsg_render_stereo (500 iterations) */
    uint32_t rng = 0xCAFEBABEU;
    wsg_chip_t fuzz_wsg;
    wsg_init(&fuzz_wsg, machine.wsg.sound_rom);
    for (int it = 0; it < 500; it++) {
        rng = rng * 1664525U + 1013904223U;
        wsg_write(&fuzz_wsg, (uint8_t)(rng & 0xFFU), (uint8_t)((rng >> 8) & 0xFFU));
        if ((it % 10) == 0) {
            int32_t fbuf[64];
            memset(fbuf, 0, sizeof(fbuf));
            wsg_render_stereo(&fuzz_wsg, fbuf, 32);
        }
    }
    printf("   ✓ Dual-slot fallback, 50-cycle ping-pong & 500-iter WSG fuzz passed.\n");

    /* 14. Multi-Section Demo Sequencer & Silicon Overture Arrangement */
    printf("14. Testing Multi-Section Sequencer (SONG_SILICON_OVERTURE)...\n");
    assert(SONG_COUNT == 5);
    assert(g_demo_songs[SONG_SILICON_OVERTURE].order_length == 10);
    assert(g_demo_songs[SONG_SILICON_OVERTURE].total_steps == 1280);
    demo_player_t dp;
    demo_player_init(&dp);
    demo_player_select(&dp, SONG_SILICON_OVERTURE);
    demo_player_play(&dp);
    const char *expected_secs[10] = {
        "INTRO", "VERSE", "PRE-CHORUS", "CHORUS", "VERSE",
        "PRE-CHORUS", "CHORUS", "BRIDGE", "CHORUS", "OUTRO"
    };
    const uint16_t step_threshold = 900 / g_demo_songs[SONG_SILICON_OVERTURE].bpm;
    assert(step_threshold == 6);
    int non_empty_reads = 0;
    for (int s = 0; s < 1280; s++) {
        uint8_t exp_order = (uint8_t)(s / 128);
        assert(dp.current_step == (uint16_t)s);
        assert(dp.current_order_idx == exp_order);
        assert(dp.section_step == (uint16_t)(s % 128));
        const demo_section_t *sec = demo_player_current_section(&dp);
        assert(sec != NULL && strcmp(sec->name, expected_secs[exp_order]) == 0);
        tracker_step_t st;
        if (demo_player_get_step(&dp, 0, &st) && st.note > 0 && st.volume > 0) {
            non_empty_reads++;
        }
        for (uint16_t t = 0; t < step_threshold; t++) {
            demo_player_tick(&dp);
        }
    }
    assert(non_empty_reads > 150);
    /* Loop wraps back to INTRO step 0 */
    assert(dp.playing == true && dp.current_step == 0 && dp.current_order_idx == 0);

    /* Non-loop halts cleanly at final step of OUTRO */
    dp.loop = false;
    demo_player_jump_section(&dp, 9);
    assert(dp.current_step == 1152 && strcmp(demo_player_current_section(&dp)->name, "OUTRO") == 0);
    for (int s = 0; s < 128; s++) {
        for (uint16_t t = 0; t < step_threshold; t++) {
            demo_player_tick(&dp);
        }
    }
    assert(dp.playing == false && dp.current_step == 1279 && dp.current_order_idx == 9);

    /* Section jump to BRIDGE (order 7 -> step 896) and bounds check on invalid index */
    demo_player_jump_section(&dp, 7);
    assert(dp.current_step == 896 && dp.current_order_idx == 7);
    assert(strcmp(demo_player_current_section(&dp)->name, "BRIDGE") == 0);
    demo_player_jump_section(&dp, 99);
    assert(dp.current_step == 896 && dp.current_order_idx == 7);
    printf("   ✓ Multi-section sequencer verified across all 10 sections (1280 steps), wrap, halt & jump.\n");

    printf("\n=========================================================================\n");
    printf(">>> ALL NATIVE C FIRMWARE UNIT TESTS PASSED 100%%! <<<\n");
    printf("=========================================================================\n");

    return 0;
}
