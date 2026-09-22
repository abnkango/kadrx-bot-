#!/bin/bash
set -o pipefail
# ============================================
# KadrX Bot Runner v2.0 - الحلقة الذكية
# ============================================
# التشغيل: bash run_bot.sh
# الإيقاف: Ctrl+C
# بالخلفية: nohup bash run_bot.sh > bot.log 2>&1 &
# ============================================

CYCLE_MINUTES=60
LOG_FILE="bot.log"

# ألوان للعرض
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# دالة للطباعة مع الوقت
log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1" | tee -a "$LOG_FILE"
}

# معالجة Ctrl+C للإيقاف الآمن
cleanup() {
    log "${RED}🛑 تم إيقاف البوت بواسطة المستخدم${NC}"
    log "${YELLOW}💾 يمكنك مراجعة السجل: tail -n 50 $LOG_FILE${NC}"
    exit 0
}

trap cleanup SIGINT SIGTERM

# ============================================
# بداية الحلقة الرئيسية
# ============================================
log "${GREEN}🚀 KadrX Bot v2.0 - بدء التشغيل${NC}"
log "⏱️ مدة الدورة: ${CYCLE_MINUTES} دقيقة"
log "📂 ملف المجموعات: groups.json"
log "=========================================="

cycle_count=0


# تدوير السجل إذا تجاوز الحجم الأقصى (5MB)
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
    
    # ----------------------------------------
    # المرحلة 1: الاستخراج والتصنيف
    # ----------------------------------------
    log "${BLUE}[1/2] الاستخراج والتصنيف...${NC}"
    python fetch_classify.py 2>&1 | tee -a "$LOG_FILE"
    
    if [ $? -eq 0 ]; then
        yes_count=$(python -c "import json; print(len(json.load(open('yes_posts.json'))))" 2>/dev/null || echo "0")
        log "${GREEN}✅ الاستخراج نجح | منشورات YES: $yes_count${NC}"
    else
        log "${RED}❌ خطأ في الاستخراج (سيتم المتابعة)${NC}"
        yes_count=0
    fi
    
    # ----------------------------------------
    # المرحلة 2: التعليق
    # ----------------------------------------
    if [ "$yes_count" -gt 0 ]; then
        log "${BLUE}[2/2] بدء التعليق...${NC}"
        python commenter.py 2>&1 | tee -a "$LOG_FILE"
        
        if [ $? -eq 0 ]; then
            log "${GREEN}✅ التعليق اكتمل بنجاح${NC}"
        else
            log "${RED}❌ خطأ في التعليق${NC}"
        fi
    else
        log "${YELLOW}⏭️ لا توجد منشورات YES للتعليق عليها${NC}"
    fi
    
    # ----------------------------------------
    # النوم حتى الدورة التالية
    # ----------------------------------------
    log "${YELLOW}💤 النوم ${CYCLE_MINUTES} دقيقة... (Ctrl+C للإيقاف)${NC}"
    log "${BLUE}==========================================${NC}"
    echo "" | tee -a "$LOG_FILE"
    
    sleep $((CYCLE_MINUTES * 60))
done
