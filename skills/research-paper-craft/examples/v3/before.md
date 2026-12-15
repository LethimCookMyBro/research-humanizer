# Sorting small batches

## Abstract

The success rate in batch A was 75%. The mean latency in batch A was 1.25 s.

## Introduction

A sorter can finish quickly and still route an item to the wrong bin. We ask how often the sorter chose the intended bin and how long it took.

We also ask whether late arrivals affected the queue.

## Methods

We used a routing check (RC) to compare the observed bin with the intended bin for each item.

We recorded the time.

## Results

The success rate in batch A was 75% (3 of 4 items). The mean latency in batch A was 1.25 s.

Fig. 1. Routing check outcomes by batch.

## Discussion

The routing check describes this batch only. The two builds used different time sources. The sample is too small to compare software versions.

## Conclusion

The success rate in batch A was 75%. The role of late arrivals remains unknown.
