package com.api.chat.admin;

import com.api.chat.client.IngestionClient;
import com.api.contract.constant.MessageRole;
import com.api.contract.common.ApiResponse;
import com.api.chat.entity.ChatMessage;
import com.api.chat.repository.ChatMessageRepository;
import com.api.chat.repository.MessageFeedbackRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.time.Duration;
import java.time.Instant;
import java.util.*;

@RestController
@RequestMapping("/admin/dashboard")
@PreAuthorize("hasRole('ADMIN')")
@RequiredArgsConstructor
public class AdminDashboardController {

    private final ChatMessageRepository messages;
    private final MessageFeedbackRepository feedbacks;
    private final IngestionClient ingestion;
    private final RestClient rest;

    @GetMapping
    public ApiResponse<Map<String, Object>> get(@RequestParam(defaultValue = "24") int hours) {
        int range = Math.max(1, Math.min(hours, 720));
        Instant now = Instant.now();
        Instant from = now.minus(Duration.ofHours(range));
        var all = messages.findAllByRoleAndCreatedDateGreaterThanEqual(
                MessageRole.ASSISTANT, from.minus(Duration.ofHours(range)));
        var current = all.stream().filter(m -> !m.getCreatedDate().isBefore(from)).toList();

        var data = new LinkedHashMap<String, Object>();
        data.put("total", current.size());
        data.put("previousTotal", all.size() - current.size());

        int buckets = 24;
        long[] volume = new long[buckets];
        long step = Math.max(1, Duration.ofHours(range).toMillis() / buckets);
        var latencies = new ArrayList<Long>();
        var intents = new HashMap<String, Integer>();
        var stages = new LinkedHashMap<String, List<Long>>();
        var scores = new ArrayList<Double>();
        long success = 0, fallback = 0, tokensIn = 0, tokensOut = 0;

        for (ChatMessage m : current) {
            int slot = (int) ((m.getCreatedDate().toEpochMilli() - from.toEpochMilli()) / step);
            volume[Math.max(0, Math.min(slot, buckets - 1))]++;
            if ("COMPLETED".equals(m.getStatus().name())) success++;
            if (m.getFallbackReason() != null) fallback++;
            if (m.getLatencyMs() != null) latencies.add(m.getLatencyMs());
            if (m.getIntent() != null) intents.merge(m.getIntent(), 1, Integer::sum);
            if (m.getTrace() == null) continue;
            JsonNode trace = JsonMapper.shared().readTree(m.getTrace());
            tokensIn += trace.path("usage").path("prompt_tokens").asLong(0);
            tokensOut += trace.path("usage").path("completion_tokens").asLong(0);
            for (String name : List.of("rewrite", "route", "retrieve", "rerank", "tools", "generate")) {
                JsonNode value = trace.path("latency_ms").path(name);
                if (value.isNumber()) stages.computeIfAbsent(name, k -> new ArrayList<>()).add(value.asLong());
            }
            double best = -1;
            for (JsonNode chunk : trace.path("retrieved")) {
                JsonNode score = chunk.path("rerank_score").isNumber()
                        ? chunk.path("rerank_score") : chunk.path("score");
                best = Math.max(best, score.asDouble(-1));
            }
            if (best >= 0) scores.add(best);
        }

        data.put("success", success);
        data.put("fallback", fallback);
        data.put("avgLatencyMs", average(latencies));
        data.put("p95LatencyMs", p95(latencies));
        data.put("tokensIn", tokensIn);
        data.put("tokensOut", tokensOut);
        data.put("volume", volume);
        data.put("volumeStart", from.toString());
        data.put("intents", intents);
        data.put("stages", stages.entrySet().stream().map(e -> Map.of(
                "name", e.getKey(), "count", e.getValue().size(),
                "avgMs", average(e.getValue()), "p95Ms", p95(e.getValue()))).toList());
        data.put("avgTopScore", scores.isEmpty() ? -1 :
                scores.stream().mapToDouble(Double::doubleValue).average().orElse(0));
        data.put("scoredCount", scores.size());

        var recent = feedbacks.findAllByUpdatedDateGreaterThanEqual(from);
        data.put("positive", recent.stream().filter(f -> "POSITIVE".equals(f.getRating())).count());
        data.put("negative", recent.stream().filter(f -> "NEGATIVE".equals(f.getRating())).count());
        data.put("unresolved", recent.stream()
                .filter(f -> "NEGATIVE".equals(f.getRating()) && !f.isResolved()).count());

        data.put("health", health());
        try {
            data.put("runs", ingestion.list());
        } catch (RuntimeException e) {
            data.put("runs", List.of());
        }
        return ApiResponse.<Map<String, Object>>builder().results(data).build();
    }

    // FastAPI trả 503 kèm báo cáo khi có phụ thuộc hỏng, nên vẫn đọc body
    private Object health() {
        try {
            return rest.get().uri("/health/ready")
                    .exchange((request, response) -> response.bodyTo(JsonNode.class));
        } catch (RuntimeException e) {
            return Map.of("status", "unreachable");
        }
    }

    private static long average(List<Long> values) {
        return Math.round(values.stream().mapToLong(Long::longValue).average().orElse(0));
    }

    private static long p95(List<Long> values) {
        if (values.isEmpty()) return 0;
        var sorted = values.stream().sorted().toList();
        return sorted.get((int) Math.ceil(sorted.size() * 0.95) - 1);
    }
}
