
; Continue a scalar with the six payload bits of one UTF-8 continuation byte.
define internal i32 @utf8_continuation(i32 %prefix, ptr %at) alwaysinline {
  %byte = load i8, ptr %at
  %low = and i8 %byte, 63
  %suffix = zext i8 %low to i32
  %high = shl i32 %prefix, 6
  %combined = or i32 %high, %suffix
  ret i32 %combined
}

; A private scalar cursor starts on a boundary in rooted, valid UTF-8.
; Its leading byte guarantees each continuation load, even at the buffer end.
; A raw cursor always consumes exactly one byte, including continuation bytes.
define internal i64 @next_utf8_value(ptr %next, ptr %end, i1 %raw, i1 %decoded) alwaysinline {
entry:
  %current = load ptr, ptr %next
  %more = icmp ne ptr %current, %end
  br i1 %more, label %select_format, label %exhausted
select_format:
  br i1 %decoded, label %cached, label %read
cached:
  ; Only a promoted scalar cursor borrows this native array of u32.
  %saved = load i32, ptr %current
  %after_saved = getelementptr inbounds i32, ptr %current, i64 1
  br label %done
read:
  %byte = load i8, ptr %current
  %first = zext i8 %byte to i32
  %after1 = getelementptr inbounds i8, ptr %current, i64 1
  %ascii = icmp sge i8 %byte, 0
  %single = or i1 %ascii, %raw
  br i1 %single, label %done, label %second
second:
  %lead = and i32 %first, 31
  %two = call i32 @utf8_continuation(i32 %lead, ptr %after1)
  %after2 = getelementptr inbounds i8, ptr %current, i64 2
  %pair = icmp ult i8 %byte, 224
  br i1 %pair, label %done, label %third
third:
  %three = call i32 @utf8_continuation(i32 %two, ptr %after2)
  %after3 = getelementptr inbounds i8, ptr %current, i64 3
  %triple = icmp ult i8 %byte, 240
  br i1 %triple, label %done, label %fourth
fourth:
  ; Four-byte sequences use only the low three bits of the lead byte.
  %prefix = and i32 %three, 32767
  %four = call i32 @utf8_continuation(i32 %prefix, ptr %after3)
  %after4 = getelementptr inbounds i8, ptr %current, i64 4
  br label %done
done:
  %after = phi ptr [%after_saved, %cached], [%after1, %read], [%after2, %second], [%after3, %third], [%after4, %fourth]
  %code = phi i32 [%saved, %cached], [%first, %read], [%two, %second], [%three, %third], [%four, %fourth]
  store ptr %after, ptr %next
  %scalar = zext i32 %code to i64
  %payload = shl nuw nsw i64 %scalar, 1
  %tagged = or i64 %payload, 1
  ret i64 %tagged
exhausted:
  ret i64 0
}
