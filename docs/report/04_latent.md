## 8. The latent space

The brief asks the notebook to project learner features into a latent space and identify behavioural clusters, and the documentation criterion asks how the latent space distributions validate the classification boundaries.

I used the classifier's own penultimate layer rather than the raw features. That is a stronger test. If the 32 dimensional activations the network learned can be projected to two dimensions and clustered into groups that align with the labels, then the decision boundary is following real structure. If the projection is one undifferentiated blob with a line drawn through it, the model is memorising.

![Left, k-means clusters in the two dimensional projection. Right, the same points coloured by the true label.](figures/fig_latent.png)

Principal component one carries 81.0 percent of the variance and component two carries 10.8, so the projection is not throwing much away. Four clusters on the projection give a silhouette of 0.584, which is a clear separation rather than a marginal one.

| Cluster | Learners | Share of test | Drop-out rate |
|---:|---:|---:|---:|
| 0 | 110 | 36.7% | 2.7% |
| 1 | 44 | 14.7% | 100% |
| 2 | 18 | 6.0% | 88.9% |
| 3 | 128 | 42.7% | 0.0% |

Two of the four clusters are pure. Cluster 1 contains 44 learners who all dropped out, and cluster 3 contains 128 who all stayed. Clusters 0 and 2 carry the ambiguity, and cluster 2 is the interesting one: 18 learners, 88.9 percent drop-out, which is where the model earns its keep and where a human would want to look.

This is what validates the boundary. The two mixed clusters account for five of the 300 test learners being misclassified, and both sit near the decision threshold rather than being scattered across the space. The boundary is not cutting through a single blob, it is separating two dense regions with a thin uncertain band between them.

The practical reading for a learner success team is that cluster 2 is a worklist. Eighteen learners in the test split, nearly all of whom left, is a group small enough to call.

<div class="pagebreak"></div>
