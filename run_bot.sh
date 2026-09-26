#!/bin/bash
set -o pipefail
# ============================================
# KadrX Bot Runner v3.0 - bot.py الموحّد
# ============================================
# التشغيل: bash run_bot.sh
# الإيقاف: Ctrl+C
# بالخلفية: nohup bash run_bot.sh > bot.log 2>&1 &
# ============================================

CYCLE_MINUTES=60
LOG_FILE="bot.log"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1" | tee -a "$LOG_FILE"
}

cleanup() {
    log "${RED}🛑 تم إيقاف البوت بواسطة المستخدم${NC}"
    log "${YELLOW}💾 يمكنك مراجعة السجل: tail -n 50 $LOG_FILE${NC}"
    exit 0
}

trap cleanup SIGINT SIGTERM

log "${GREEN}🚀 KadrX Bot v3.0 - بدء التشغيل${NC}"
log "⏱️ مدة الدورة: ${CYCLE_MINUTES} دقيقة"
log "📂 ملف المجموعات: groups.json"
log "=========================================="

cycle_count=0
MAX_LOG_SIZE=$((5 * 1024 * 1024))

rotate_log() {
    if [ -f "$LOG_FILE" ]; then
        size=$(stat -c%s "$LOG_FILE" 2>/dev/null || stat -f%z "$LOG_FILE" 2>/dev/null || echo 0)
        if [ "$size" -gt "$MAX_LOG_SIZE" ]; then
            mv "$LOG_FILE" "${LOG_FILE}.old"
            echo "🔄 تم تدوير bot.log (تجاوز الحجم الأقصى)" > "$LOG_FILE"
        fi
    fi
}

while true; do
    rotate_log
    cycle_count=$((cycle_count + 1))

    echo "" | tee -a "$LOG_FILE"
    log "${GREEN}=========================================="
    log "🔄 الدورة رقم: $cycle_count"
    log "==========================================${NC}"

    log "${BLUE}تشغيل bot.py (جمع + تصنيف + تعليق)...${NC}"
    PYTHONUNBUFFERED=1 python -u bot.py 2>&1 | tee -a "$LOG_FILE"

    if [ $? -eq 0 ]; then
        log "${GREEN}✅ الدورة اكتملت بنجاح${NC}"
    else
        log "${RED}❌ خطأ أثناء تشغيل bot.py (سيتم المتابعة في الدورة القادمة)${NC}"
    fi

    log "${YELLOW}💤 النوم ${CYCLE_MINUTES} دقيقة... (Ctrl+C للإيقاف)${NC}"
    log "${BLUE}==========================================${NC}"
    echo "" | tee -a "$LOG_FILE"

    sleep $((CYCLE_MINUTES * 60))
done
